"""Юнит-тесты для CRUD операций и утилит."""
import pytest
from datetime import datetime, timedelta

from app.crud import (
    generate_short_code,
    create_user,
    get_user_by_username,
    get_user_by_email,
    create_short_link,
    get_link_by_short_code,
    update_short_link,
    delete_short_link,
    increment_click_count,
    search_links_by_original_url,
    get_expired_links,
    cleanup_expired_links,
)
from app.schemas import LinkCreate, LinkUpdate
from app.core.security import get_password_hash, verify_password, create_access_token, decode_access_token
from app.models import ShortLink


class TestGenerateShortCode:
    """Тесты генерации короткого кода."""

    def test_generate_short_code_length(self):
        """Проверка длины сгенерированного кода."""
        code = generate_short_code()
        assert len(code) == 8

    def test_generate_short_code_custom_length(self):
        """Проверка генерации кода заданной длины."""
        code = generate_short_code(length=12)
        assert len(code) == 12

    def test_generate_short_code_alphanumeric(self):
        """Проверка что код содержит только буквы и цифры."""
        code = generate_short_code()
        assert code.isalnum()

    def test_generate_short_code_uniqueness(self):
        """Проверка уникальности генерируемых кодов."""
        codes = [generate_short_code() for _ in range(100)]
        assert len(set(codes)) == 100


class TestPasswordHashing:
    """Тесты хэширования паролей."""

    def test_password_hash_different(self):
        """Хэш пароля отличается от оригинала."""
        password = "testpassword123"
        hashed = get_password_hash(password)
        assert hashed != password

    def test_password_verify_success(self):
        """Проверка правильного пароля."""
        password = "testpassword123"
        hashed = get_password_hash(password)
        assert verify_password(password, hashed) is True

    def test_password_verify_wrong(self):
        """Проверка неправильного пароля."""
        password = "testpassword123"
        hashed = get_password_hash(password)
        assert verify_password("wrongpassword", hashed) is False

    def test_password_different_hashes(self):
        """Одинаковые пароли дают разные хэши."""
        password = "testpassword123"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        assert hash1 != hash2


class TestJWTToken:
    """Тесты JWT токенов."""

    def test_create_access_token(self):
        """Создание токена доступа."""
        data = {"sub": "testuser"}
        token = create_access_token(data)
        assert token is not None
        assert isinstance(token, str)

    def test_decode_access_token_success(self):
        """Декодирование правильного токена."""
        data = {"sub": "testuser"}
        token = create_access_token(data)
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == "testuser"

    def test_decode_access_token_invalid(self):
        """Декодирование неправильного токена."""
        payload = decode_access_token("invalid_token")
        assert payload is None

    def test_decode_access_token_expired(self):
        """Декодирование истекшего токена."""
        data = {"sub": "testuser"}
        token = create_access_token(data, expires_delta=timedelta(seconds=-1))
        payload = decode_access_token(token)
        assert payload is None


class TestCRUDUser:
    """Тесты CRUD операций с пользователями."""

    def test_create_user(self, db_session):
        """Создание пользователя."""
        user = create_user(
            db=db_session,
            username="cruduser",
            email="crud@example.com",
            hashed_password=get_password_hash("password123"),
        )
        assert user.username == "cruduser"
        assert user.email == "crud@example.com"
        assert user.id is not None

    def test_get_user_by_username(self, db_session, test_user):
        """Получение пользователя по username."""
        user = get_user_by_username(db_session, "testuser")
        assert user is not None
        assert user.username == "testuser"

    def test_get_user_by_username_not_found(self, db_session):
        """Получение несуществующего пользователя."""
        user = get_user_by_username(db_session, "nonexistent")
        assert user is None

    def test_get_user_by_email(self, db_session, test_user):
        """Получение пользователя по email."""
        user = get_user_by_email(db_session, "test@example.com")
        assert user is not None
        assert user.email == "test@example.com"


class TestCRUDLink:
    """Тесты CRUD операций с ссылками."""

    def test_create_short_link(self, db_session, test_user):
        """Создание короткой ссылки."""
        link_data = LinkCreate(original_url="https://test.com")
        link = create_short_link(
            db=db_session,
            link_data=link_data,
            owner_id=test_user.id,
            is_anonymous=False,
        )
        assert link.original_url in ["https://test.com", "https://test.com/"]
        assert link.owner_id == test_user.id
        assert link.is_anonymous is False

    def test_create_short_link_with_alias(self, db_session):
        """Создание ссылки с кастомным алиасом."""
        link_data = LinkCreate(
            original_url="https://test.com",
            custom_alias="customalias",
        )
        link = create_short_link(
            db=db_session,
            link_data=link_data,
            is_anonymous=True,
        )
        assert link.custom_alias == "customalias"
        assert link.short_code == "customalias"
        assert link.original_url in ["https://test.com", "https://test.com/"]

    def test_get_link_by_short_code(self, db_session, test_link):
        """Получение ссылки по коду."""
        link = get_link_by_short_code(db_session, "test123")
        assert link is not None
        assert link.short_code == "test123"

    def test_get_link_by_short_code_not_found(self, db_session):
        """Получение несуществующей ссылки."""
        link = get_link_by_short_code(db_session, "nonexistent")
        assert link is None

    def test_update_short_link(self, db_session, test_link):
        """Обновление ссылки."""
        link_data = LinkUpdate(original_url="https://updated.com")
        updated_link = update_short_link(db_session, test_link, link_data)
        assert updated_link.original_url in ["https://updated.com", "https://updated.com/"]

    def test_delete_short_link(self, db_session, test_link):
        """Удаление ссылки."""
        result = delete_short_link(db_session, test_link)
        assert result is True
        assert test_link.is_deleted is True

    def test_increment_click_count(self, db_session, test_link):
        """Увеличение счетчика переходов."""
        initial_count = test_link.click_count
        updated_link = increment_click_count(db_session, test_link)
        assert updated_link.click_count == initial_count + 1
        assert updated_link.last_accessed_at is not None

    def test_search_links_by_url(self, db_session, test_link):
        """Поиск ссылок по URL."""
        links = search_links_by_original_url(db_session, "example")
        assert len(links) >= 1
        assert links[0].short_code == "test123"


class TestExpiredLinks:
    """Тесты для истекших ссылок."""

    def test_get_expired_links(self, db_session, test_user):
        """Получение истекших ссылок."""
        expired_link = ShortLink(
            short_code="expired123",
            original_url="https://expired.com",
            owner_id=test_user.id,
            is_anonymous=False,
            expires_at=datetime.utcnow() - timedelta(days=1),
        )
        db_session.add(expired_link)
        db_session.commit()

        links = get_expired_links(db_session)
        assert len(links) >= 1

    def test_cleanup_expired_links(self, db_session, test_user):
        """Очистка истекших ссылок."""
        expired_link = ShortLink(
            short_code="expired456",
            original_url="https://expired.com",
            owner_id=test_user.id,
            is_anonymous=False,
            expires_at=datetime.utcnow() - timedelta(days=1),
        )
        db_session.add(expired_link)
        db_session.commit()

        count = cleanup_expired_links(db_session)
        assert count >= 1
        assert expired_link.is_deleted is True
