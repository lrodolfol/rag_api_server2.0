"""Unit tests for :class:`EvolutionApiClient` using a simulated HTTP transport."""

import json
import logging

import httpx
import pytest

from app.infrastructure.config import EvolutionApiConfig
from app.infrastructure.evolution import EvolutionApiClient

INSTANCE = "teste01"
API_KEY = "super-secret-apikey"
NUMBER = "553598509829"
TEXT = "Resposta confidencial do RAG"
EXPECTED_URL = "http://localhost:3030/message/sendText/teste01"


def _build_client(
    transport: httpx.MockTransport | None = None,
    base_url: str = "http://localhost:3030",
) -> EvolutionApiClient:
    config = EvolutionApiConfig(base_url=base_url, timeout_seconds=5)
    return EvolutionApiClient(config, transport=transport)


def _recording_transport(
    requests: list[httpx.Request], status_code: int = 200
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status_code, json={"echo": TEXT, "number": NUMBER})

    return httpx.MockTransport(handler)


def _raising_transport(error: httpx.HTTPError) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    return httpx.MockTransport(handler)


def _assert_no_sensitive_data(caplog: pytest.LogCaptureFixture) -> None:
    for sensitive in (API_KEY, TEXT, NUMBER):
        assert sensitive not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [200, 201])
async def test_should_return_true_and_send_expected_request_when_status_is_2xx(
    status_code: int,
) -> None:
    # Arrange
    requests: list[httpx.Request] = []
    client = _build_client(_recording_transport(requests, status_code))

    # Act
    result = await client.send_text(INSTANCE, API_KEY, NUMBER, TEXT)

    # Assert
    assert result is True
    assert len(requests) == 1
    request = requests[0]
    assert request.method == "POST"
    assert str(request.url) == EXPECTED_URL
    assert request.headers["Content-Type"] == "application/json"
    assert request.headers["apikey"] == API_KEY
    assert json.loads(request.content) == {"number": NUMBER, "text": TEXT}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "base_url", ["http://localhost:3030", "http://localhost:3030/"]
)
async def test_should_build_same_url_with_or_without_trailing_slash(
    base_url: str,
) -> None:
    # Arrange
    requests: list[httpx.Request] = []
    client = _build_client(_recording_transport(requests), base_url=base_url)

    # Act
    await client.send_text(INSTANCE, API_KEY, NUMBER, TEXT)

    # Assert
    assert str(requests[0].url) == EXPECTED_URL


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [401, 500])
async def test_should_return_false_and_log_error_when_status_is_not_2xx(
    status_code: int, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    client = _build_client(_recording_transport([], status_code))

    # Act
    with caplog.at_level(logging.ERROR):
        result = await client.send_text(INSTANCE, API_KEY, NUMBER, TEXT)

    # Assert
    assert result is False
    assert len(caplog.records) == 1
    assert caplog.records[0].levelno == logging.ERROR
    assert str(status_code) in caplog.text
    assert INSTANCE in caplog.text
    _assert_no_sensitive_data(caplog)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [httpx.ConnectError("connection refused"), httpx.ReadTimeout("timed out")],
)
async def test_should_return_false_and_log_error_when_http_error_occurs(
    error: httpx.HTTPError, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    client = _build_client(_raising_transport(error))

    # Act
    with caplog.at_level(logging.ERROR):
        result = await client.send_text(INSTANCE, API_KEY, NUMBER, TEXT)

    # Assert
    assert result is False
    assert len(caplog.records) == 1
    assert caplog.records[0].levelno == logging.ERROR
    assert type(error).__name__ in caplog.text
    assert INSTANCE in caplog.text
    _assert_no_sensitive_data(caplog)


@pytest.mark.asyncio
async def test_should_not_log_anything_when_send_succeeds(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    client = _build_client(_recording_transport([]))

    # Act
    with caplog.at_level(logging.DEBUG):
        await client.send_text(INSTANCE, API_KEY, NUMBER, TEXT)

    # Assert
    _assert_no_sensitive_data(caplog)
