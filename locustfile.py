"""
Locust файл для нагрузочного тестирования URL Shortener API.

Запуск:
    locust -f locustfile.py --host=http://localhost:8000

Или без веб-интерфейса:
    locust -f locustfile.py --host=http://localhost:8000 --headless -u 100 -r 10 -t 60s
"""
import random
import string
from locust import HttpUser, task, between, events
from datetime import datetime, timedelta


class URLShortenerUser(HttpUser):
    """Пользователь для тестирования URL Shortener."""

    wait_time = between(1, 3)  # Пауза между задачами 1-3 секунды
    token = None

    def on_start(self):
        """Выполняется при запуске пользователя."""
        # Регистрируем тестового пользователя
        username = "".join(random.choices(string.ascii_lowercase, k=10))
        register_response = self.client.post(
            "/auth/register",
            json={
                "username": username,
                "email": f"{username}@test.com",
                "password": "password123",
            },
        )
        if register_response.status_code == 201:
            # Получаем токен
            login_response = self.client.post(
                "/auth/login",
                data={"username": username, "password": "password123"},
            )
            if login_response.status_code == 200:
                self.token = login_response.json().get("access_token")

    @task(3)
    def create_short_link(self):
        """Создание короткой ссылки (вес 3)."""
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        random_url = "".join(random.choices(string.ascii_lowercase, k=10))
        self.client.post(
            "/links/shorten",
            json={"original_url": f"https://example.com/{random_url}"},
            headers=headers,
            name="/links/shorten",
        )

    @task(2)
    def create_link_with_alias(self):
        """Создание ссылки с кастомным алиасом (вес 2)."""
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        alias = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
        self.client.post(
            "/links/shorten",
            json={
                "original_url": f"https://example.com/{alias}",
                "custom_alias": alias,
            },
            headers=headers,
            name="/links/shorten [with alias]",
        )

    @task(5)
    def redirect_to_url(self):
        """Переход по короткой ссылке (вес 5)."""
        # Создаем ссылку и сразу переходим по ней
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        random_id = "".join(random.choices(string.ascii_lowercase, k=6))
        
        # Создаем ссылку
        create_response = self.client.post(
            "/links/shorten",
            json={"original_url": f"https://example.com/{random_id}"},
            headers=headers,
        )
        
        if create_response.status_code == 201:
            short_code = create_response.json().get("short_code")
            if short_code:
                # Переходим по ссылке (без редиректа)
                self.client.get(
                    f"/links/{short_code}",
                    allow_redirects=False,
                    name="/links/{short_code} [redirect]",
                )

    @task(2)
    def get_link_stats(self):
        """Получение статистики ссылки (вес 2)."""
        # Создаем ссылку и получаем статистику
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        random_id = "".join(random.choices(string.ascii_lowercase, k=6))
        
        create_response = self.client.post(
            "/links/shorten",
            json={"original_url": f"https://example.com/{random_id}"},
            headers=headers,
        )
        
        if create_response.status_code == 201:
            short_code = create_response.json().get("short_code")
            if short_code:
                self.client.get(
                    f"/links/{short_code}/stats",
                    name="/links/{short_code}/stats",
                )

    @task(1)
    def search_links(self):
        """Поиск ссылок по URL (вес 1)."""
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        self.client.get(
            "/links/search?original_url=example",
            headers=headers,
            name="/links/search",
        )

    @task(1)
    def get_my_links(self):
        """Получение списка своих ссылок (вес 1)."""
        if self.token:
            self.client.get(
                "/links/my",
                headers={"Authorization": f"Bearer {self.token}"},
                name="/links/my",
            )


class AnonymousUser(HttpUser):
    """Анонимный пользователь (без регистрации)."""

    wait_time = between(2, 5)

    @task(3)
    def create_anonymous_link(self):
        """Создание анонимной ссылки."""
        random_url = "".join(random.choices(string.ascii_lowercase, k=10))
        self.client.post(
            "/links/shorten",
            json={"original_url": f"https://anonymous.com/{random_url}"},
            name="/links/shorten [anonymous]",
        )

    @task(2)
    def redirect_anonymous(self):
        """Переход по анонимной ссылке."""
        random_id = "".join(random.choices(string.ascii_lowercase, k=6))
        
        create_response = self.client.post(
            "/links/shorten",
            json={"original_url": f"https://anonymous.com/{random_id}"},
        )
        
        if create_response.status_code == 201:
            short_code = create_response.json().get("short_code")
            if short_code:
                self.client.get(
                    f"/links/{short_code}",
                    allow_redirects=False,
                    name="/links/{short_code} [anonymous redirect]",
                )


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Событие при начале тестирования."""
    print("\n" + "=" * 60)
    print("НАЧАЛО НАГРУЗОЧНОГО ТЕСТИРОВАНИЯ")
    print("=" * 60)
    print(f"Target host: {environment.host}")
    print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60 + "\n")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Событие при окончании тестирования."""
    print("\n" + "=" * 60)
    print("ЗАВЕРШЕНИЕ НАГРУЗОЧНОГО ТЕСТИРОВАНИЯ")
    print("=" * 60)
    print(f"End time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Статистика
    stats = environment.stats
    print(f"\nВсего запросов: {stats.total.num_requests}")
    print(f"Неудачных запросов: {stats.total.num_failures}")
    print(f"Среднее время ответа: {stats.total.avg_response_time:.2f} мс")
    print("=" * 60 + "\n")
