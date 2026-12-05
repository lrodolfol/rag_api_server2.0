"""Shared fixtures for the whole test suite.

The application lifespan seeds the categories catalog into Redis. Tests start
the app (``with TestClient(app)``) without a real Redis, so the default category
service is replaced by one backed by an in-memory Redis. Tests that need a
specific service still override ``get_category_service`` on the app.

The routes under ``/companies`` require the ``x-api-key`` header. The expected
key comes from a fake :class:`AuthConfig` (``TEST_API_KEY``), so no test needs
the real ``RAG_API_KEY`` or ``env.json``.
"""

import pytest
from fakeredis import FakeAsyncRedis

from app.api import dependencies
from app.application.categories import CategoryService
from app.infrastructure.config import AuthConfig, CategoriesConfig
from app.infrastructure.redis import RedisCategoryRepository

TEST_API_KEY = "test-api-key"
TEST_AUTH_CONFIG = AuthConfig(api_key=TEST_API_KEY, header_name="x-api-key")

TEST_CATEGORIES_CONFIG = CategoriesConfig(
    redis_key="knowledge_categories", initial=["ALIMENTAÇÃO"], fallback="OUTROS"
)


def _in_memory_category_service() -> CategoryService:
    repository = RedisCategoryRepository(
        FakeAsyncRedis(decode_responses=True), TEST_CATEGORIES_CONFIG
    )
    return CategoryService(repository=repository, config=TEST_CATEGORIES_CONFIG)


@pytest.fixture(autouse=True)
def _in_memory_categories_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the lifespan seed away from the real Redis and configuration."""
    monkeypatch.setattr(dependencies, "_category_service", _in_memory_category_service)


@pytest.fixture(autouse=True)
def _fake_auth_config(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide a fake API key instead of reading ``RAG_API_KEY`` from the env."""
    monkeypatch.setattr(dependencies, "_auth_config", lambda: TEST_AUTH_CONFIG)
