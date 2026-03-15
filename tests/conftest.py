import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.core.security import get_password_hash
from app.models import User, ShortLink


# URL для тестовой SQLite БД (в памяти)
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

# Создаем тестовый движок
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

# Создаем сессию
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db_session():
    """Фикстура для создания сессии БД."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session):
    """Фикстура для создания тестового клиента."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db_session):
    """Создание тестового пользователя."""
    user = User(
        username="testuser",
        email="test@example.com",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_user2(db_session):
    """Создание второго тестового пользователя."""
    user = User(
        username="testuser2",
        email="test2@example.com",
        hashed_password=get_password_hash("password456"),
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_link(db_session, test_user):
    """Создание тестовой ссылки."""
    link = ShortLink(
        short_code="test123",
        original_url="https://example.com",
        owner_id=test_user.id,
        is_anonymous=False,
        click_count=5,
    )
    db_session.add(link)
    db_session.commit()
    db_session.refresh(link)
    return link


@pytest.fixture
def test_anonymous_link(db_session):
    """Создание анонимной тестовой ссылки."""
    link = ShortLink(
        short_code="anon456",
        original_url="https://anonymous.com",
        is_anonymous=True,
        click_count=2,
    )
    db_session.add(link)
    db_session.commit()
    db_session.refresh(link)
    return link


@pytest.fixture
def auth_token(client, test_user):
    """Получение токена для тестового пользователя."""
    response = client.post(
        "/auth/login",
        data={"username": "testuser", "password": "password123"},
    )
    if response.status_code == 200:
        return response.json()["access_token"]
    return None


@pytest.fixture
def auth_headers(auth_token):
    """Заголовки с токеном авторизации."""
    if auth_token:
        return {"Authorization": f"Bearer {auth_token}"}
    return {}
