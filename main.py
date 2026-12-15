"""
Главный файл приложения "Магазин спортивного инвентаря"
Лабораторная работа №4
Тема: Магазин спортивного инвентаря (тема одногруппника)
"""
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from middleware.forbidden import forbidden_middleware
from middleware.rate_limit import rate_limit_middleware
from routers import auth, categories, products, orders, statistics

app = FastAPI(
    title="Магазин спортивного инвентаря",
    description="REST API для магазина спортивного инвентаря. Лабораторная работа №4",
    version="1.0.0"
)

# CORS middleware — создаём экземпляр явно, чтобы PyCharm не ругался
cors_middleware = CORSMiddleware(
    app=app,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключаем middleware (порядок важен!)
app.middleware("http")(rate_limit_middleware)
app.middleware("http")(forbidden_middleware)

# Подключаем роутеры с префиксом /api/v1
app.include_router(auth.router, prefix="/api/v1", tags=["auth"])
app.include_router(categories.router, prefix="/api/v1", tags=["categories"])
app.include_router(products.router, prefix="/api/v1", tags=["products"])
app.include_router(orders.router, prefix="/api/v1", tags=["orders"])
app.include_router(statistics.router, prefix="/api/v1", tags=["statistics"])


@app.get("/")
def root():
    """Корневой endpoint для проверки работы сервера."""
    return {
        "message": "Магазин спортивного инвентаря — API v1",
        "docs": "/docs",
        "openapi": "/openapi.json"
    }


@app.get("/health")
def health_check():
    """Endpoint для проверки здоровья сервера."""
    return {"status": "ok"}