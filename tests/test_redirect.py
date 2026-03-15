"""Тесты для редиректа и статистики."""
import pytest
from fastapi import status
from datetime import datetime, timedelta

from app.models import ShortLink


class TestRedirect:
    """Тесты редиректа."""

    def test_redirect_success(self, client, test_link):
        """Успешный редирект на оригинальный URL."""
        response = client.get(f"/links/{test_link.short_code}", follow_redirects=False)
        assert response.status_code == status.HTTP_307_TEMPORARY_REDIRECT
        assert test_link.original_url in response.headers["location"]

    def test_redirect_increments_click_count(self, client, test_link, db_session):
        """Редирект увеличивает счетчик переходов."""
        initial_count = test_link.click_count
        client.get(f"/links/{test_link.short_code}", follow_redirects=False)
        db_session.refresh(test_link)
        assert test_link.click_count == initial_count + 1

    def test_redirect_not_found(self, client):
        """Редирект по несуществующему коду."""
        response = client.get("/links/nonexistent", follow_redirects=False)
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_redirect_expired_link(self, client, db_session, test_user):
        """Редирект по истекшей ссылке."""
        expired_link = ShortLink(
            short_code="expired",
            original_url="https://expired.com",
            owner_id=test_user.id,
            is_anonymous=False,
            expires_at=datetime.utcnow() - timedelta(days=1),
        )
        db_session.add(expired_link)
        db_session.commit()

        response = client.get("/links/expired", follow_redirects=False)
        assert response.status_code == status.HTTP_410_GONE

    def test_redirect_deleted_link(self, client, db_session, test_user):
        """Редирект по удаленной ссылке."""
        deleted_link = ShortLink(
            short_code="deleted",
            original_url="https://deleted.com",
            owner_id=test_user.id,
            is_anonymous=False,
            is_deleted=True,
        )
        db_session.add(deleted_link)
        db_session.commit()

        response = client.get("/links/deleted", follow_redirects=False)
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestLinkStats:
    """Тесты статистики ссылок."""

    def test_get_stats_success(self, client, test_link):
        """Получение статистики ссылки."""
        response = client.get(f"/links/{test_link.short_code}/stats")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["short_code"] == test_link.short_code
        assert data["original_url"] == test_link.original_url
        assert "click_count" in data
        assert "created_at" in data

    def test_get_stats_not_found(self, client):
        """Получение статистики несуществующей ссылки."""
        response = client.get("/links/nonexistent/stats")
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_get_stats_fields(self, client, test_link):
        """Проверка всех полей статистики."""
        response = client.get(f"/links/{test_link.short_code}/stats")
        data = response.json()
        assert "short_code" in data
        assert "original_url" in data
        assert "custom_alias" in data
        assert "click_count" in data
        assert "created_at" in data
        assert "last_accessed_at" in data
        assert "expires_at" in data
        assert "is_anonymous" in data
