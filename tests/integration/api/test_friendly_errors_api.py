"""Integration tests for the friendly error messages of the online chat.

The HTTP layer is exercised end to end with a FastAPI ``TestClient`` and the
services are replaced with fakes via dependency override. On ``/chat`` the 500
and 422 envelopes carry one of :data:`FRIENDLY_ERROR_MESSAGES`; the 429 keeps
the rate-limit text and the other routes keep their previous error bodies.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_rate_limiter,
    get_registration_service,
    get_search_service,
)
from app.api.errors.handlers import INTERNAL_ERROR_MESSAGE
from app.domain import (
    FRIENDLY_ERROR_MESSAGES,
    CompanyRegistrationRequest,
    VectorRepositoryError,
)
from app.infrastructure.rate_limit import InMemoryRateLimiter
from app.infrastructure.rate_limit.limiter import RATE_LIMIT_MESSAGE
from app.infrastructure.redis import HistoryChannel
from app.main import create_app

CHAT_BODY: dict[str, str] = {"message": "onde comer?", "user_code": "4567895465"}
API_KEY_HEADERS: dict[str, str] = {"x-api-key": "test-api-key"}


class _FailingSearchService:
    """Search service that fails with the given exception before any message."""

    def __init__(self, error: Exception) -> None:
        self._error = error

    async def search(
        self, channel: HistoryChannel, user_key: str, question: str
    ) -> list[str]:
        raise self._error


class _OkSearchService:
    async def search(
        self, channel: HistoryChannel, user_key: str, question: str
    ) -> list[str]:
        return ["ok"]


class _FailingRegistrationService:
    async def register(self, registration: CompanyRegistrationRequest) -> None:
        raise VectorRepositoryError("pinecone internal detail")


def _chat_client(service: Any, limiter: InMemoryRateLimiter | None = None) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_search_service] = lambda: service
    app.dependency_overrides[get_rate_limiter] = lambda: limiter or InMemoryRateLimiter()
    return TestClient(app, raise_server_exceptions=False)


def _assert_friendly_envelope(body: dict[str, Any], status: int, code: str) -> None:
    assert body["status_code"] == status
    assert body["message"] in FRIENDLY_ERROR_MESSAGES
    assert body["errors"] == [code]


@pytest.mark.parametrize(
    "error",
    [RuntimeError("boom internal detail"), VectorRepositoryError("internal detail")],
)
def test_should_return_friendly_500_on_chat_failure(error: Exception) -> None:
    client = _chat_client(_FailingSearchService(error))

    response = client.post("/chat", json=CHAT_BODY)

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/json")
    _assert_friendly_envelope(response.json(), 500, "internal_error")
    assert "internal detail" not in response.text


@pytest.mark.parametrize(
    "body",
    [{"user_code": "4567895465"}, {"message": "onde comer?"}, {}],
)
def test_should_return_friendly_422_on_invalid_chat_payload(body: dict[str, str]) -> None:
    client = _chat_client(_OkSearchService())

    response = client.post("/chat", json=body)

    assert response.status_code == 422
    _assert_friendly_envelope(response.json(), 422, "validation_error")
    assert "detail" not in response.json()


def test_should_keep_rate_limit_message_on_chat() -> None:
    client = _chat_client(_OkSearchService(), InMemoryRateLimiter(max_messages=1))

    client.post("/chat", json=CHAT_BODY)
    blocked = client.post("/chat", json=CHAT_BODY)

    assert blocked.status_code == 429
    assert blocked.json()["message"] == RATE_LIMIT_MESSAGE
    assert blocked.json()["errors"] == ["rate_limit_exceeded"]


def test_should_keep_generic_500_message_on_companies() -> None:
    app = create_app()
    app.dependency_overrides[get_registration_service] = _FailingRegistrationService
    client = TestClient(app, raise_server_exceptions=False)
    payload = {
        "user_code": "123",
        "request": {
            "name": "Padaria",
            "descricao": "bolos",
            "email": "shop@example.com",
            "address": "rua a",
            "telephone": "1199999",
            "detalhes": "detalhes",
        },
    }

    response = client.post("/companies", json=payload, headers=API_KEY_HEADERS)

    assert response.status_code == 500
    assert response.json()["message"] == INTERNAL_ERROR_MESSAGE


@pytest.mark.parametrize(
    ("path", "headers"), [("/companies", API_KEY_HEADERS), ("/whatsapp", {})]
)
def test_should_keep_default_422_body_outside_chat(
    path: str, headers: dict[str, str]
) -> None:
    client = TestClient(create_app())

    response = client.post(path, json={}, headers=headers)

    assert response.status_code == 422
    assert "detail" in response.json()
    assert "message" not in response.json()
