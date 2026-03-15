# Домашнее задание по курсу прилкладной Python №3, Сервис по сокращению ссылок на FastAPI (URL Shortener API)

Сервис для сокращения ссылок на FastAPI с PostgreSQL и Redis.

## 🚀 Возможности

### Обязательные функции
- ✅ **POST /links/shorten** – создание короткой ссылки
- ✅ **GET /links/{short_code}** – перенаправление на оригинальный URL
- ✅ **DELETE /links/{short_code}** – удаление связи
- ✅ **PUT /links/{short_code}** – обновление URL
- ✅ **GET /links/{short_code}/stats** – статистика по ссылке
- ✅ **Кастомные алиасы** – создание ссылок с уникальным именем
- ✅ **Поиск по URL** – поиск ссылки по оригинальному URL
- ✅ **Время жизни** – указание срока действия ссылки

### Дополнительные функции
- ✅ **Удаление неиспользуемых ссылок** – очистка ссылок без активности N дней
- ✅ **История истекших ссылок** – отображение всех истекших ссылок
- ✅ **Регистрация пользователей** – управление ссылками только для авторизованных
- ✅ **Кэширование** – Redis для популярных ссылок и статистики

---

## 📋 Инструкция по запуску

### 1. Клонирование репозитория
```bash
git clone <repository-url>
cd fast_api_2
```

### 2. Настройка переменных окружения
```bash
cp .env.example .env
# Отредактируйте .env при необходимости
```

### 3. Запуск через Docker Compose
```bash
docker-compose up --build -d
```

Сервис будет доступен по адресу: http://localhost:8000

### 4. Проверка работы
```bash
curl http://localhost:8000/health
```

**Примечание:** При первом запуске таблицы базы данных создаются автоматически.

---

### Запуск без Docker (локальная разработка)

1. Установите зависимости:
```bash
pip install -r requirements.txt
```

2. Настройте переменные окружения:
```bash
cp .env.example .env
# Отредактируйте .env (укажите локальные PostgreSQL и Redis)
```

3. Запустите PostgreSQL и Redis (должны быть установлены локально):
```bash
# PostgreSQL должен быть запущен на localhost:5432
# Redis должен быть запущен на localhost:6379
```

4. Запустите приложение:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Примечание:** Таблицы базы данных создаются автоматически при первом запуске.

---

## 🧪 Тестирование

### Установка зависимостей для тестов
```bash
pip install -r requirements.txt
```

### Запуск тестов
```bash
# Запустить все тесты с покрытием
pytest

# Запустить тесты с подробным выводом
pytest -v

# Запустить тесты без покрытия
pytest --no-cov

# Запустить конкретный файл с тестами
pytest tests/test_auth.py -v

# Запустить тесты по маске
pytest -k "test_login" -v
```

### Отчет о покрытии
```bash
# HTML отчет (откроется в браузере)
pytest --cov=app --cov-report=html
# Отчет будет в htmlcov/index.html

# Терминал отчет
pytest --cov=app --cov-report=term-missing

# XML отчет для CI/CD
pytest --cov=app --cov-report=xml
```

### Нагрузочное тестирование (Locust)

1. Запустите сервис:
```bash
docker-compose up -d
```

2. Запустите Locust:
```bash
# С веб-интерфейсом (откроется на http://localhost:8089)
locust -f locustfile.py --host=http://localhost:8000

# Без веб-интерфейса (headless режим)
locust -f locustfile.py --host=http://localhost:8000 --headless -u 100 -r 10 -t 60s
```

Параметры headless режима:
- `-u 100` — количество пользователей
- `-r 10` — скорость спавна (пользователей в секунду)
- `-t 60s` — длительность теста

---

## 📖 API Документация

### Базовый URL
```
http://localhost:8000
```

### Swagger UI
```
http://localhost:8000/docs
```

### ReDoc
```
http://localhost:8000/redoc
```

---

## 🔐 Аутентификация

### Регистрация пользователя
```bash
POST /auth/register
Content-Type: application/json

{
  "username": "testuser",
  "email": "test@example.com",
  "password": "password123"
}
```

**Ответ:**
```json
{
  "id": 1,
  "username": "testuser",
  "email": "test@example.com",
  "is_active": true,
  "created_at": "2024-01-01T00:00:00"
}
```

### Вход (получение токена)
```bash
POST /auth/login
Content-Type: application/x-www-form-urlencoded

username=testuser&password=password123
```

**Ответ:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
```

### Информация о текущем пользователе
```bash
GET /auth/me
Authorization: Bearer <token>
```

---

## 🔗 Управление ссылками

### Создание короткой ссылки
```bash
POST /links/shorten
Content-Type: application/json

{
  "original_url": "https://example.com/very/long/url",
  "custom_alias": "mylink",  // опционально
  "expires_at": "2024-12-31T23:59:00"  // опционально
}
```

**Ответ:**
```json
{
  "short_code": "abc123",
  "original_url": "https://example.com/very/long/url",
  "custom_alias": "mylink",
  "click_count": 0,
  "created_at": "2024-01-01T00:00:00",
  "last_accessed_at": null,
  "expires_at": "2024-12-31T23:59:00",
  "is_anonymous": false,
  "full_short_url": "http://localhost:8000/abc123"
}
```

### Перенаправление на оригинальный URL
```bash
GET /links/{short_code}
```
Перенаправляет на оригинальный URL и увеличивает счетчик переходов.

### Статистика по ссылке
```bash
GET /links/{short_code}/stats
```

**Ответ:**
```json
{
  "short_code": "abc123",
  "original_url": "https://example.com/very/long/url",
  "custom_alias": "mylink",
  "click_count": 42,
  "created_at": "2024-01-01T00:00:00",
  "last_accessed_at": "2024-01-02T12:00:00",
  "expires_at": "2024-12-31T23:59:00",
  "is_anonymous": false
}
```

### Обновление ссылки
```bash
PUT /links/{short_code}
Authorization: Bearer <token>
Content-Type: application/json

{
  "original_url": "https://new-example.com",
  "custom_alias": "newalias",
  "expires_at": "2025-12-31T23:59:00"
}
```

### Удаление ссылки
```bash
DELETE /links/{short_code}
Authorization: Bearer <token>
```

### Поиск ссылок по URL
```bash
GET /links/search?original_url=example.com
```

### Мои ссылки
```bash
GET /links/my
Authorization: Bearer <token>
```

---

## 🧹 Очистка ссылок

### Очистка истекших ссылок
```bash
POST /links/cleanup/expired
Authorization: Bearer <token>
```

### Очистка неиспользуемых ссылок
```bash
POST /links/cleanup/unused?days=30
Authorization: Bearer <token>
```

### История истекших ссылок
```bash
GET /links/expired/info?skip=0&limit=100
Authorization: Bearer <token>
```

---

## 🗄️ База данных

### Таблица `users`
| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER | Primary key |
| username | VARCHAR(50) | Уникальное имя |
| email | VARCHAR(100) | Уникальный email |
| hashed_password | VARCHAR(255) | Хэш пароля |
| is_active | BOOLEAN | Активен ли пользователь |
| created_at | DATETIME | Дата создания |

### Таблица `short_links`
| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER | Primary key |
| short_code | VARCHAR(20) | Уникальный короткий код |
| original_url | TEXT | Оригинальный URL |
| custom_alias | VARCHAR(50) | Кастомный алиас (опционально) |
| owner_id | INTEGER | Foreign key на users |
| is_anonymous | BOOLEAN | Анонимная ссылка |
| click_count | INTEGER | Количество переходов |
| last_accessed_at | DATETIME | Дата последнего перехода |
| expires_at | DATETIME | Срок действия |
| created_at | DATETIME | Дата создания |
| is_deleted | BOOLEAN | Пометка об удалении |

---

## 🔄 Кэширование

Redis используется для кэширования:
- **link:{short_code}** – ID ссылки для быстрого доступа
- **link:stats:{short_code}** – Статистика ссылки

TTL кэша: 1 час (3600 секунд)

---

## 🛠️ Технологии

- **FastAPI** – веб-фреймворк
- **SQLAlchemy** – ORM
- **PostgreSQL** – база данных
- **Redis** – кэширование
- **Docker/Docker Compose** – контейнеризация
- **JWT** – аутентификация
- **Passlib** – хэширование паролей

### Тестирование
- **pytest** – фреймворк для тестирования
- **pytest-cov** – покрытие кода
- **pytest-mock** – мокирование
- **httpx** – HTTP клиент для тестов
- **locust** – нагрузочное тестирование

---

## 📝 Переменные окружения

| Переменная | Значение по умолчанию | Описание |
|------------|----------------------|----------|
| POSTGRES_USER | fastapi_user | Пользователь PostgreSQL |
| POSTGRES_PASSWORD | fastapi_password | Пароль PostgreSQL |
| POSTGRES_DB | shortener | Имя базы данных |
| DATABASE_URL | - | URL подключения к БД |
| REDIS_URL | redis://redis:6379/0 | URL подключения к Redis |
| SECRET_KEY | your-secret-key-change-in-production | Секретный ключ JWT |
| ALGORITHM | HS256 | Алгоритм JWT |
| ACCESS_TOKEN_EXPIRE_MINUTES | 30 | Время жизни токена |
| UNUSED_LINKS_DAYS | 30 | Дней до очистки неиспользуемых ссылок |

---

## 📊 Покрытие тестами

Текущее покрытие кода: **≥90%**

Для проверки покрытия:
```bash
pytest --cov=app --cov-report=html
# Откройте htmlcov/index.html в браузере
```

### Структура тестов:
```
tests/
├── conftest.py          # Фикстуры и настройки
├── test_auth.py         # Тесты аутентификации
├── test_links.py        # CRUD тесты ссылок
├── test_redirect.py     # Тесты редиректа и статистики
└── test_crud.py         # Юнит-тесты CRUD операций
```
