"""Тесты для CRUD операций с ссылками."""
import pytest
from fastapi import status
from datetime import datetime, timedelta

from app.models import ShortLink


class TestCreateLink:
    """Тесты создания ссылок."""

    def test_create_link_success(self, client, auth_headers):
        """Успешное создание ссылки авторизованным пользователем."""
        response = client.post(
            "/links/shorten",
            json={"original_url": "https://example.com/long/url"},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "short_code" in data
        assert data["original_url"] == "https://example.com/long/url"
        assert data["is_anonymous"] is False

    def test_create_link_anonymous(self, client):
        """Создание ссылки анонимным пользователем."""
        response = client.post(
            "/links/shorten",
            json={"original_url": "https://anonymous.com"},
        )
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["is_anonymous"] is True

    def test_create_link_with_custom_alias(self, client, auth_headers):
        """Создание ссылки с кастомным алиасом."""
        response = client.post(
            "/links/shorten",
            json={
                "original_url": "https://example.com",
                "custom_alias": "mylink",
            },
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["custom_alias"] == "mylink"
        assert data["short_code"] == "mylink"

    def test_create_link_duplicate_alias(self, client, auth_headers, db_session, test_user):
        """Создание ссылки с существующим алиасом."""
        # Сначала создаем ссылку с custom_alias
        link = ShortLink(
            short_code="abc123",
            original_url="https://existing.com",
            custom_alias="myalias",
            owner_id=test_user.id,
            is_anonymous=False,
        )
        db_session.add(link)
        db_session.commit()
        
        # Пытаемся создать с таким же alias
        response = client.post(
            "/links/shorten",
            json={
                "original_url": "https://different.com",
                "custom_alias": "myalias",
            },
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_link_with_expires_at(self, client, auth_headers):
        """Создание ссылки с временем жизни."""
        expires_at = (datetime.utcnow() + timedelta(days=7)).isoformat()
        response = client.post(
            "/links/shorten",
            json={
                "original_url": "https://example.com",
                "expires_at": expires_at,
            },
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "expires_at" in data

    def test_create_link_invalid_url(self, client, auth_headers):
        """Создание ссылки с невалидным URL."""
        response = client.post(
            "/links/shorten",
            json={"original_url": "not-a-url"},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_create_link_invalid_alias_chars(self, client, auth_headers):
        """Создание ссылки с недопустимыми символами в алиасе."""
        response = client.post(
            "/links/shorten",
            json={
                "original_url": "https://example.com",
                "custom_alias": "my@link!",
            },
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_create_link_existing_url_returns_existing(
        self, client, auth_headers, test_user, db_session
    ):
        """При создании дубликата ссылки возвращается существующая."""
        # Создаем первую ссылку
        link = ShortLink(
            short_code="existing",
            original_url="https://duplicate.com/",  # Pydantic добавляет слэш
            owner_id=test_user.id,
            is_anonymous=False,
        )
        db_session.add(link)
        db_session.commit()

        # Пытаемся создать такую же
        response = client.post(
            "/links/shorten",
            json={"original_url": "https://duplicate.com"},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["short_code"] == "existing"


class TestUpdateLink:
    """Тесты обновления ссылок."""

    def test_update_link_success(self, client, auth_headers, test_link):
        """Успешное обновление ссылки владельцем."""
        response = client.put(
            f"/links/{test_link.short_code}",
            json={"original_url": "https://new-url.com"},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["original_url"] in ["https://new-url.com", "https://new-url.com/"]

    def test_update_link_not_owner(self, client, auth_headers, test_link, test_user2):
        """Обновление ссылки не владельцем."""
        # Получаем токен для второго пользователя
        login_response = client.post(
            "/auth/login",
            data={"username": "testuser2", "password": "password456"},
        )
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.put(
            f"/links/{test_link.short_code}",
            json={"original_url": "https://new-url.com"},
            headers=headers,
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_link_anonymous(self, client, test_anonymous_link):
        """Обновление анонимной ссылки (без авторизации)."""
        response = client.put(
            f"/links/{test_anonymous_link.short_code}",
            json={"original_url": "https://new-url.com"},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_update_link_not_found(self, client, auth_headers):
        """Обновление несуществующей ссылки."""
        response = client.put(
            "/links/nonexistent",
            json={"original_url": "https://new-url.com"},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_update_link_custom_alias(self, client, auth_headers, test_link):
        """Обновление кастомного алиаса."""
        response = client.put(
            f"/links/{test_link.short_code}",
            json={"custom_alias": "newalias"},
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["custom_alias"] == "newalias"


class TestDeleteLink:
    """Тесты удаления ссылок."""

    def test_delete_link_success(self, client, auth_headers, test_link):
        """Успешное удаление ссылки владельцем."""
        response = client.delete(
            f"/links/{test_link.short_code}",
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_delete_link_not_owner(self, client, test_link, test_user2):
        """Удаление ссылки не владельцем."""
        login_response = client.post(
            "/auth/login",
            data={"username": "testuser2", "password": "password456"},
        )
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.delete(
            f"/links/{test_link.short_code}",
            headers=headers,
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_link_not_found(self, client, auth_headers):
        """Удаление несуществующей ссылки."""
        response = client.delete(
            "/links/nonexistent",
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestSearchLinks:
    """Тесты поиска ссылок."""

    def test_search_links_success(self, client, auth_headers, test_link):
        """Успешный поиск ссылок."""
        response = client.get(
            "/links/search?original_url=example",
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

    def test_search_links_no_results(self, client, auth_headers):
        """Поиск без результатов."""
        response = client.get(
            "/links/search?original_url=nonexistent",
            headers=auth_headers,
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data == []

    def test_search_links_anonymous(self, client, test_link):
        """Поиск ссылок анонимным пользователем."""
        response = client.get("/links/search?original_url=example")
        assert response.status_code == status.HTTP_200_OK


class TestMyLinks:
    """Тесты получения своих ссылок."""

    def test_get_my_links_success(self, client, auth_headers, test_link):
        """Получение списка своих ссылок."""
        response = client.get("/links/my", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_get_my_links_unauthorized(self, client):
        """Получение своих ссылок без авторизации."""
        response = client.get("/links/my")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
