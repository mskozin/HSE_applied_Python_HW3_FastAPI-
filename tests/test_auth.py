"""Тесты для аутентификации и регистрации."""
import pytest
from fastapi import status

from app.models import User
from app.core.security import get_password_hash


class TestRegister:
    """Тесты регистрации пользователей."""

    def test_register_success(self, client):
        """Успешная регистрация нового пользователя."""
        response = client.post(
            "/auth/register",
            json={
                "username": "newuser",
                "email": "newuser@example.com",
                "password": "password123",
            },
        )
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["username"] == "newuser"
        assert data["email"] == "newuser@example.com"
        assert "id" in data
        assert "hashed_password" not in data

    def test_register_duplicate_username(self, client, test_user):
        """Регистрация с существующим username должна вернуть ошибку."""
        response = client.post(
            "/auth/register",
            json={
                "username": "testuser",
                "email": "different@example.com",
                "password": "password123",
            },
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        detail = response.json()["detail"].lower()
        assert "username" in detail or "именем" in detail or "существует" in detail

    def test_register_duplicate_email(self, client, test_user):
        """Регистрация с существующим email должна вернуть ошибку."""
        response = client.post(
            "/auth/register",
            json={
                "username": "differentuser",
                "email": "test@example.com",
                "password": "password123",
            },
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "email" in response.json()["detail"].lower()

    def test_register_short_username(self, client):
        """Регистрация с коротким username (< 3 символов)."""
        response = client.post(
            "/auth/register",
            json={
                "username": "ab",
                "email": "short@example.com",
                "password": "password123",
            },
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_register_short_password(self, client):
        """Регистрация с коротким паролем (< 6 символов)."""
        response = client.post(
            "/auth/register",
            json={
                "username": "validuser",
                "email": "valid@example.com",
                "password": "12345",
            },
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_register_invalid_email(self, client):
        """Регистрация с невалидным email."""
        response = client.post(
            "/auth/register",
            json={
                "username": "validuser",
                "email": "invalid-email",
                "password": "password123",
            },
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestLogin:
    """Тесты аутентификации."""

    def test_login_success(self, client, test_user):
        """Успешный вход."""
        response = client.post(
            "/auth/login",
            data={"username": "testuser", "password": "password123"},
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password(self, client, test_user):
        """Вход с неправильным паролем."""
        response = client.post(
            "/auth/login",
            data={"username": "testuser", "password": "wrongpassword"},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_login_nonexistent_user(self, client):
        """Вход с несуществующим пользователем."""
        response = client.post(
            "/auth/login",
            data={"username": "nonexistent", "password": "password123"},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_login_inactive_user(self, client, db_session):
        """Вход неактивного пользователя."""
        user = User(
            username="inactiveuser",
            email="inactive@example.com",
            hashed_password=get_password_hash("password123"),
            is_active=False,
        )
        db_session.add(user)
        db_session.commit()

        response = client.post(
            "/auth/login",
            data={"username": "inactiveuser", "password": "password123"},
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST


class TestGetCurrentUser:
    """Тесты получения информации о текущем пользователе."""

    def test_get_current_user_success(self, client, auth_headers, test_user):
        """Успешное получение информации о пользователе."""
        response = client.get("/auth/me", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["username"] == "testuser"
        assert data["email"] == "test@example.com"

    def test_get_current_user_unauthorized(self, client):
        """Получение информации без токена."""
        response = client.get("/auth/me")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_get_current_user_invalid_token(self, client):
        """Получение информации с невалидным токеном."""
        response = client.get(
            "/auth/me",
            headers={"Authorization": "Bearer invalid_token"},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
