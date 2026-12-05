"""Integration tests for the ``x-api-key`` check on ``/companies``.

The HTTP layer runs through a FastAPI ``TestClient`` with fake registration and
deletion services, and the expected key comes from the ``AuthConfig`` provided
by the shared ``tests/conftest.py`` fixture (no real ``env.json`` is loaded).
"""

import logging

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from app.api.dependencies import (
    get_auth_config,
    get_deletion_service,
    get_rate_limiter,
    get_registration_service,
    get_search_service,
    get_whatsapp_message_service,
)
from app.domain import CompanyDeletionRequest, CompanyRegistrationRequest
from app.infrastructure.config import AuthConfig
from app.main import create_app

API_KEY = "test-api-key"
UNAUTHORIZED_BODY = {
    "status_code": 401,
    "message": "Unauthorized",
    "errors": ["unauthorized"],
}
REGISTRATION_PAYLOAD = {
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
DELETION_PAYLOAD = {"user_code": "123"}


class _FakeRegistrationService:
    def __init__(self) -> None:
        self.calls: list[CompanyRegistrationRequest] = []

    async def register(self, registration: CompanyRegistrationRequest) -> None:
        self.calls.append(registration)


class _FakeDeletionService:
    def __init__(self) -> None:
        self.calls: list[CompanyDeletionRequest] = []

    async def delete(self, request: CompanyDeletionRequest) -> None:
        self.calls.append(request)


class _Services:
    def __init__(self) -> None:
        self.registration = _FakeRegistrationService()
        self.deletion = _FakeDeletionService()

    @property
    def call_count(self) -> int:
        return len(self.registration.calls) + len(self.deletion.calls)


@pytest.fixture
def services() -> _Services:
    return _Services()


@pytest.fixture
def client(services: _Services) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_registration_service] = lambda: services.registration
    app.dependency_overrides[get_deletion_service] = lambda: services.deletion
    return TestClient(app, raise_server_exceptions=False)


def _call(
    client: TestClient, method: str, headers: dict[str, str], payload: object = None
) -> Response:
    if payload is None:
        payload = REGISTRATION_PAYLOAD if method == "POST" else DELETION_PAYLOAD
    return client.request(method, "/companies", json=payload, headers=headers)


METHODS = pytest.mark.parametrize("method", ["POST", "DELETE"])


@METHODS
@pytest.mark.parametrize(
    "headers",
    [{}, {"x-api-key": ""}, {"x-api-key": "wrong-key"}],
    ids=["missing", "empty", "wrong"],
)
def test_should_return_401_without_valid_api_key(
    client: TestClient, services: _Services, method: str, headers: dict[str, str]
) -> None:
    # Act
    response = _call(client, method, headers)

    # Assert
    assert response.status_code == 401
    assert response.json() == UNAUTHORIZED_BODY
    assert services.call_count == 0


@pytest.mark.parametrize(
    ("method", "expected_status"), [("POST", 201), ("DELETE", 200)]
)
def test_should_call_service_with_valid_api_key(
    client: TestClient, services: _Services, method: str, expected_status: int
) -> None:
    # Act
    response = _call(client, method, {"x-api-key": API_KEY})

    # Assert
    assert response.status_code == expected_status
    assert response.json()["errors"] == []
    assert services.call_count == 1


@METHODS
@pytest.mark.parametrize(
    "authorization", [None, "Bearer anything", "Bearer " + API_KEY, "garbage"]
)
def test_should_ignore_authorization_header(
    client: TestClient, method: str, authorization: str | None
) -> None:
    # Arrange
    base = {} if authorization is None else {"Authorization": authorization}

    # Act
    without_key = _call(client, method, base)
    with_key = _call(client, method, {**base, "x-api-key": API_KEY})

    # Assert: only the x-api-key decides.
    assert without_key.status_code == 401
    assert with_key.status_code in (200, 201)


@METHODS
@pytest.mark.parametrize("payload", [{}, {"user_code": ""}])
def test_should_return_422_without_user_code_when_key_is_valid(
    client: TestClient, services: _Services, method: str, payload: dict
) -> None:
    # Act
    response = _call(client, method, {"x-api-key": API_KEY}, payload)

    # Assert
    assert response.status_code == 422
    assert services.call_count == 0


@METHODS
def test_should_check_api_key_before_validating_body(
    client: TestClient, services: _Services, method: str
) -> None:
    # Act
    response = _call(client, method, {}, {})

    # Assert
    assert response.status_code == 401
    assert services.call_count == 0


@METHODS
def test_should_not_log_received_value_or_key(
    client: TestClient, method: str, caplog: pytest.LogCaptureFixture
) -> None:
    # Act
    with caplog.at_level(logging.DEBUG):
        _call(client, method, {"x-api-key": "received-wrong-value"})
        _call(client, method, {"x-api-key": API_KEY})

    # Assert
    assert "received-wrong-value" not in caplog.text
    assert API_KEY not in caplog.text


def test_should_use_overridden_auth_config(services: _Services) -> None:
    # Arrange
    app = create_app()
    app.dependency_overrides[get_registration_service] = lambda: services.registration
    app.dependency_overrides[get_auth_config] = lambda: AuthConfig(
        api_key="other-key", header_name="x-api-key"
    )
    client = TestClient(app)

    # Act
    rejected = _call(client, "POST", {"x-api-key": API_KEY})
    accepted = _call(client, "POST", {"x-api-key": "other-key"})

    # Assert
    assert rejected.status_code == 401
    assert accepted.status_code == 201


def test_should_keep_health_public(client: TestClient) -> None:
    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 200


@pytest.mark.parametrize("path", ["/chat", "/whatsapp"])
def test_should_not_require_api_key_on_search_routes(path: str) -> None:
    # Arrange: services are never reached because the body is invalid.
    app = create_app()
    for dependency in (
        get_search_service,
        get_rate_limiter,
        get_whatsapp_message_service,
    ):
        app.dependency_overrides[dependency] = lambda: None
    client = TestClient(app)

    # Act: an invalid body reaches validation, so no key check ran first.
    response = client.post(path, json={})

    # Assert
    assert response.status_code == 422
