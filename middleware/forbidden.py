"""
Middleware для проверки прав доступа (403 FORBIDDEN).
Проверяет роль пользователя перед выполнением защищённых endpoint-ов.
"""
from fastapi import Request
from fastapi.responses import JSONResponse
import asyncpg
from config import DATABASE_URL

# Пути, требующие определённых ролей (метод + путь)
ROLE_REQUIRED_PATHS = {
    "POST": {
        "/api/v1/categories": ["OPERATOR", "ADMIN"],
        "/api/v1/products": ["OPERATOR", "ADMIN"],
        "/api/v1/orders": ["USER"],
        "/api/v1/operators": ["ADMIN"],
    },
    "PATCH": {
        "/api/v1/categories/": ["OPERATOR", "ADMIN"],
        "/api/v1/products/": ["OPERATOR", "ADMIN"],
        "/api/v1/orders/": ["OPERATOR", "ADMIN"],
        "/api/v1/operators/": ["ADMIN"],
        "/api/v1/users/": ["ADMIN"],
    },
    "DELETE": {
        "/api/v1/categories/": ["ADMIN"],
        "/api/v1/products/": ["ADMIN"],
    },
    "GET": {
        "/api/v1/orders": ["OPERATOR", "ADMIN"],
        "/api/v1/operators": ["ADMIN"],
        "/api/v1/statistics": ["ADMIN"],
    },
}

# Пути, требующие авторизации (любой метод)
AUTH_REQUIRED_PATHS = [
    "/api/v1/account",
    "/api/v1/orders/my",
    "/api/v1/auth/logout",
]


async def get_user_role_from_db(user_id: str) -> str | None:
    """Получает роль пользователя из БД по его ID."""
    try:
        conn = await asyncpg.connect(
            DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        )
        try:
            row = await conn.fetchrow(
                "SELECT role, is_logged_in, is_blocked FROM app.accounts WHERE id = $1",
                user_id
            )
            if row:
                return row["role"] if row["is_logged_in"] and not row["is_blocked"] else None
            return None
        finally:
            await conn.close()
    except (asyncpg.PostgresError, OSError, ConnectionError):
        return None


def check_path_matches(request_path: str, pattern: str) -> bool:
    """Проверяет, соответствует ли путь паттерну (с учётом {id})."""
    if pattern.endswith("/"):
        return request_path.startswith(pattern)
    return request_path == pattern


def is_auth_required(path: str, method: str) -> bool:
    """
    Проверяет, требует ли конкретный метод+путь авторизации.
    ВАЖНО: учитывает HTTP-метод, а не только путь!
    """
    # 1. Проверяем пути, требующие авторизации для любого метода
    if path in AUTH_REQUIRED_PATHS:
        return True

    # 2. Проверяем пути, требующие конкретных ролей для данного метода
    if method in ROLE_REQUIRED_PATHS:
        for pattern in ROLE_REQUIRED_PATHS[method].keys():
            if check_path_matches(path, pattern):
                return True

    return False


def get_required_roles(path: str, method: str) -> list[str] | None:
    """Возвращает список разрешённых ролей для данного метода+пути, или None."""
    if method in ROLE_REQUIRED_PATHS:
        for pattern, allowed_roles in ROLE_REQUIRED_PATHS[method].items():
            if check_path_matches(path, pattern):
                return allowed_roles
    return None


async def forbidden_middleware(request: Request, call_next):
    """
    Middleware для проверки прав доступа.
    Возвращает 403 FORBIDDEN, если у пользователя недостаточно прав.
    Возвращает 401 UNAUTHORIZED, если пользователь не авторизован.
    """
    path = request.url.path
    method = request.method

    # Проверяем, требует ли конкретный метод+путь авторизации
    if not is_auth_required(path, method):
        # Публичный endpoint — пропускаем без проверки
        return await call_next(request)

    # Endpoint требует авторизации — проверяем заголовок
    user_id = request.headers.get("X-User-Id")

    if not user_id:
        return JSONResponse(
            status_code=401,
            content={
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": "Требуется авторизация"
                }
            }
        )

    role = await get_user_role_from_db(user_id)

    if role is None:
        return JSONResponse(
            status_code=401,
            content={
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": "Пользователь не найден или не авторизован"
                }
            }
        )

    # Проверяем, есть ли ограничения по ролям для этого метода+пути
    allowed_roles = get_required_roles(path, method)

    if allowed_roles is not None and role not in allowed_roles:
        return JSONResponse(
            status_code=403,
            content={
                "error": {
                    "code": "FORBIDDEN",
                    "message": f"Недостаточно прав. Требуется одна из ролей: {', '.join(allowed_roles)}"
                }
            }
        )

    response = await call_next(request)
    return response