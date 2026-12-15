import os

# URL базы данных берётся из переменной окружения (Render) или используется локальный
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:ТВОЙ_ПАРОЛЬ@localhost:5432/sports_shop"
)

# Rate limiting
RATE_LIMIT_MAX_REQUESTS = 100  # максимум запросов
RATE_LIMIT_PERIOD = 60  # за период в секундах