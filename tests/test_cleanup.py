"""Тесты для дополнительных функций: очистка и история ссылок."""
import pytest
from fastapi import status
from datetime import datetime, timedelta

from app.models import ShortLink


class TestExpiredLinksInfo:
    """Тесты для получения информации об истекших ссылках."""

    def test_get_expired_links_info_success(self, client, auth_headers, test_user, db_session):
        """Получение информации об истекших ссылках."""
        # Создаем истекшую ссылку
        expired_link = ShortLink(
            short_code="expired123",
            original_url="https://expired.com",
            owner_id=test_user.id,
            is_anonymous=False,
            expires_at=datetime.utcnow() - timedelta(days=1),
            click_count=10,
            is_deleted=True,
        )
        db_session.add(expired_link)
        db_session.commit()

        response = client.get("/links/expired/info", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "links" in data
        assert "total" in data

    def test_get_expired_links_info_unauthorized(self, client):
        """Получение информации об истекших ссылках без авторизации."""
        response = client.get("/links/expired/info")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_get_expired_links_info_empty(self, client, auth_headers):
        """Получение информации когда нет истекших ссылок."""
        response = client.get("/links/expired/info", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["links"] == []
        assert data["total"] == 0


class TestCleanupExpired:
    """Тесты для очистки истекших ссылок."""

    def test_cleanup_expired_success(self, client, auth_headers, test_user, db_session):
        """Очистка истекших ссылок."""
        # Создаем истекшую ссылку
        expired_link = ShortLink(
            short_code="expired456",
            original_url="https://expired.com",
            owner_id=test_user.id,
            is_anonymous=False,
            expires_at=datetime.utcnow() - timedelta(days=1),
            is_deleted=False,
        )
        db_session.add(expired_link)
        db_session.commit()

        response = client.post("/links/cleanup/expired", headers=auth_headers)
        assert response.status_code == status.HTTP_204_NO_CONTENT

        # Проверяем что ссылка помечена как удаленная
        db_session.refresh(expired_link)
        assert expired_link.is_deleted is True

    def test_cleanup_expired_unauthorized(self, client):
        """Очистка истекших ссылок без авторизации."""
        response = client.post("/links/cleanup/expired")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestCleanupUnused:
    """Тесты для очистки неиспользуемых ссылок."""

    def test_cleanup_unused_success(self, client, auth_headers, test_user, db_session):
        """Очистка неиспользуемых ссылок."""
        # Создаем старую ссылку без переходов
        old_link = ShortLink(
            short_code="old123",
            original_url="https://old.com",
            owner_id=test_user.id,
            is_anonymous=False,
            created_at=datetime.utcnow() - timedelta(days=60),
            last_accessed_at=None,
            is_deleted=False,
        )
        db_session.add(old_link)
        db_session.commit()

        response = client.post("/links/cleanup/unused?days=30", headers=auth_headers)
        assert response.status_code == status.HTTP_204_NO_CONTENT

        # Проверяем что ссылка помечена как удаленная
        db_session.refresh(old_link)
        assert old_link.is_deleted is True

    def test_cleanup_unused_unauthorized(self, client):
        """Очистка неиспользуемых ссылок без авторизации."""
        response = client.post("/links/cleanup/unused")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_cleanup_unused_keeps_recent_links(self, client, auth_headers, test_user, db_session):
        """Очистка неиспользуемых ссылок сохраняет недавние."""
        # Создаем недавнюю ссылку
        recent_link = ShortLink(
            short_code="recent123",
            original_url="https://recent.com",
            owner_id=test_user.id,
            is_anonymous=False,
            created_at=datetime.utcnow() - timedelta(days=5),
            last_accessed_at=None,
            is_deleted=False,
        )
        db_session.add(recent_link)
        db_session.commit()

        response = client.post("/links/cleanup/unused?days=30", headers=auth_headers)
        assert response.status_code == status.HTTP_204_NO_CONTENT

        # Проверяем что ссылка НЕ помечена как удаленная
        db_session.refresh(recent_link)
        assert recent_link.is_deleted is False
