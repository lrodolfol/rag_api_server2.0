"""Integration tests: EvolutionAPI client built from the real ``env.example.json``.

The configuration is loaded from disk (secrets injected via environment
variables) and the HTTP layer is replaced by an ``httpx.MockTransport`` acting
as a fake EvolutionAPI server, so no real network call is made.
"""

import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from app.infrastructure.config import get_config
from app.infrastructure.evolution import EvolutionApiClient

PROJECT_ROOT = Path(__file__).resolve().parents[3]
EXAMPLE_CONFIG = PROJECT_ROOT / "env.example.json"

SECRET_ENV_VARS: tuple[str, ...] = (
    "OPEN_IA_API_KEY",
    "PINECONE_API_KEY",
    "REDIS_PASSWORD",
    "CLOUD_ACCESS_KEY",
    "CLOUD_SECRET_KEY",
    "DATA_BASE_PASSWORD",
    "RAG_API_KEY",
    "ANALYTICS_HASH_SALT",
)


@pytest.fixture(autouse=True)
def _prepare_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    get_config.cache_clear()
    monkeypatch.setenv("CONFIG_FILE", str(EXAMPLE_CONFIG))
    monkeypatch.setenv("ENVIRONMENT", "dev")
    for env_var in SECRET_ENV_VARS:
        monkeypatch.setenv(env_var, "integration-secret")
    yield
    get_config.cache_clear()


class FakeEvolutionServer:
    """Records received requests and answers like the EvolutionAPI."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status_code, json={"status": "PENDING"})


@pytest.mark.asyncio
async def test_should_send_text_to_url_built_from_real_configuration() -> None:
    # Arrange
    server = FakeEvolutionServer(status_code=201)
    config = get_config().evolution_api
    client = EvolutionApiClient(config, transport=httpx.MockTransport(server.handle))

    # Act
    result = await client.send_text("teste01", "integration-apikey", "5535", "Olá")

    # Assert
    assert result is True
    request = server.requests[0]
    assert str(request.url) == "http://localhost:3030/message/sendText/teste01"
    assert request.headers["apikey"] == "integration-apikey"
    assert json.loads(request.content) == {"number": "5535", "text": "Olá"}


@pytest.mark.asyncio
async def test_should_return_false_when_fake_server_rejects_request() -> None:
    # Arrange
    server = FakeEvolutionServer(status_code=401)
    config = get_config().evolution_api
    client = EvolutionApiClient(config, transport=httpx.MockTransport(server.handle))

    # Act
    result = await client.send_text("teste01", "wrong-apikey", "5535", "Olá")

    # Assert
    assert result is False
    assert len(server.requests) == 1
