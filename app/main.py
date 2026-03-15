from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, engine, init_db
from app.endpoints import auth, links


@asynccontextmanager
async def lifespan(app: FastAPI):
    """События при запуске и завершении приложения."""
    # При запуске создаем таблицы БД
    init_db()
    yield


app = FastAPI(
    title="URL Shortener API",
    description="""
## Сервис сокращения ссылок

### Возможности:
- **Создание коротких ссылок** - сократите длинный URL
- **Кастомные алиасы** - создавайте свои короткие имена
- **Статистика** - отслеживайте количество переходов
- **Время жизни** - устанавливайте срок действия ссылок
- **Аналитика** - история истекших ссылок
- **Очистка** - автоматическое удаление неиспользуемых ссылок

### Авторизация:
1. Зарегистрируйтесь через `/auth/register`
2. Получите токен через `/auth/login`
3. Используйте токен в заголовке `Authorization: Bearer <token>`
    """,
    version="1.0.0",
    lifespan=lifespan,
)

# Подключаем роутеры
app.include_router(auth.router)
app.include_router(links.router)


@app.get("/", tags=["root"])
def root():
    """Корневой endpoint."""
    return {
        "message": "URL Shortener API",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health", tags=["health"])
def health_check():
    """Проверка здоровья сервиса."""
    return {"status": "healthy"}
