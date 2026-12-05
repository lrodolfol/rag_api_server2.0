"""Unit tests for the inbound ``x-api-key`` dependency."""

import logging

import pytest
from starlette.requests import Request

from app.api.dependencies import require_api_key
from app.domain import AuthenticationError
from app.infrastructure.config import AuthConfig

API_KEY = "test-api-key"
AUTH_CONFIG = AuthConfig(api_key=API_KEY, header_name="x-api-key")


def _request(headers: dict[str, str]) -> Request:
    scope = {
        "type": "http",
        "method": "POST",
        "scheme": "http",
        "server": ("testserver", 80),
        "path": "/companies",
        "root_path": "",
        "query_string": b"",
        "headers": [
            (name.lower().encode(), value.encode()) for name, value in headers.items()
        ],
    }
    return Request(scope)


@pytest.mark.asyncio
async def test_should_accept_request_with_matching_api_key() -> None:
    # Arrange
    request = _request({"x-api-key": API_KEY})

    # Act / Assert: no exception means the request is allowed.
    await require_api_key(request, AUTH_CONFIG)


@pytest.mark.asyncio
async def test_should_read_header_name_case_insensitively() -> None:
    # Arrange
    request = _request({"X-API-KEY": API_KEY})

    # Act / Assert
    await require_api_key(request, AUTH_CONFIG)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"x-api-key": ""},
        {"x-api-key": "wrong-key"},
        {"x-api-key": f"{API_KEY} "},
        {"authorization": f"Bearer {API_KEY}"},
    ],
    ids=["missing", "empty", "wrong", "padded", "only-authorization"],
)
async def test_should_reject_request_without_valid_api_key(
    headers: dict[str, str],
) -> None:
    # Arrange
    request = _request(headers)

    # Act / Assert
    with pytest.raises(AuthenticationError) as error:
        await require_api_key(request, AUTH_CONFIG)
    assert API_KEY not in str(error.value)


@pytest.mark.asyncio
async def test_should_use_configured_header_name() -> None:
    # Arrange
    config = AuthConfig(api_key=API_KEY, header_name="x-custom-key")
    request = _request({"x-api-key": API_KEY})

    # Act / Assert: the default header is ignored when another one is configured.
    with pytest.raises(AuthenticationError):
        await require_api_key(request, config)
    await require_api_key(_request({"x-custom-key": API_KEY}), config)


@pytest.mark.asyncio
async def test_should_log_rejection_without_received_value_or_key(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    request = _request({"x-api-key": "received-wrong-value"})

    # Act
    with caplog.at_level(logging.WARNING), pytest.raises(AuthenticationError):
        await require_api_key(request, AUTH_CONFIG)

    # Assert
    assert "POST /companies" in caplog.text
    assert "received-wrong-value" not in caplog.text
    assert API_KEY not in caplog.text
