"""
Middleware для ограничения количества запросов (429 TOO MANY REQUESTS).
Использует in-memory хранилище для подсчёта запросов по IP.
"""
from fastapi import Request
from fastapi.responses import JSONResponse
import time
from collections import defaultdict
from config import RATE_LIMIT_MAX_REQUESTS, RATE_LIMIT_PERIOD


class RateLimiter:
    """Простой rate limiter на основе словаря."""

    def __init__(self, max_requests: int = 100, period: int = 60):
        self.max_requests = max_requests
        self.period = period
        self.requests: dict[str, list[float]] = defaultdict(list)

    def is_rate_limited(self, client_ip: str) -> bool:
        """Проверяет, превышен ли лимит запросов для IP."""
        now = time.time()

        self.requests[client_ip] = [
            t for t in self.requests[client_ip]
            if now - t < self.period
        ]

        if len(self.requests[client_ip]) >= self.max_requests:
            return True

        self.requests[client_ip].append(now)
        return False


rate_limiter = RateLimiter(
    max_requests=RATE_LIMIT_MAX_REQUESTS,
    period=RATE_LIMIT_PERIOD
)


def get_client_ip(request: Request) -> str:
    """Получает IP клиента из запроса."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    client = request.client
    if client is not None:
        return client.host
    return "unknown"


async def rate_limit_middleware(request: Request, call_next):
    """
    Middleware для ограничения количества запросов.
    Возвращает 429 TOO MANY REQUESTS при превышении лимита.
    """
    client_ip = get_client_ip(request)

    if request.url.path in ["/docs", "/redoc", "/openapi.json", "/"]:
        return await call_next(request)

    if rate_limiter.is_rate_limited(client_ip):
        return JSONResponse(
            status_code=429,
            content={
                "error": {
                    "code": "TOO_MANY_REQUESTS",
                    "message": f"Превышен лимит запросов: {RATE_LIMIT_MAX_REQUESTS} за {RATE_LIMIT_PERIOD} секунд",
                    "retry_after": RATE_LIMIT_PERIOD
                }
            },
            headers={"Retry-After": str(RATE_LIMIT_PERIOD)}
        )

    response = await call_next(request)
    return response