"""Integration tests for the EvolutionAPI webhook endpoint (``POST /whatsapp``).

The HTTP layer runs end to end with a FastAPI ``TestClient``. The WhatsApp
service is the real :class:`WhatsAppMessageService` with the real in-memory
deduplication registry, wired through ``dependency_overrides`` to a fake search
service and a fake EvolutionAPI client, so no external provider is contacted.
``TestClient`` runs the background tasks before returning the response, so the
sends can be asserted right after the request.
"""

import copy
from typing import Any

from fastapi.testclient import TestClient

from app.api.dependencies import get_whatsapp_message_service
from app.application.whatsapp import WhatsAppMessageService
from app.domain import FRIENDLY_ERROR_MESSAGES, OpenIaException
from app.infrastructure.message_dedup import InMemoryProcessedMessageRegistry
from app.infrastructure.redis import HistoryChannel
from app.main import create_app

API_KEY = "test-evolution-api-key"

# Webhook from ``chat-por-whatsapp.md`` (section 1), trimmed of the device metadata.
SPEC_WEBHOOK: dict[str, Any] = {
    "event": "messages.upsert",
    "instance": "teste01",
    "data": {
        "key": {
            "remoteJid": "553598509829@s.whatsapp.net",
            "remoteJidAlt": "553598509829@s.whatsapp.net",
            "fromMe": False,
            "id": "AC3839886AD6C436B434B2FEDA6C70F5",
            "participant": "",
            "addressingMode": "lid",
        },
        "pushName": "Rodolfo",
        "status": "DELIVERY_ACK",
        "message": {"conversation": "Paz do semhor", "messageContextInfo": {}},
        "messageType": "conversation",
        "messageTimestamp": 1795975697,
        "instanceId": "f9b1af4c-eef6-423f-8279-297a67820a45",
        "source": "android",
    },
    "destination": "http://host.docker.internal:8000/health2",
    "date_time": "2026-11-29T15:08:18.020Z",
    "sender": "553591743986@s.whatsapp.net",
    "server_url": "http://localhost:3030",
    "apikey": API_KEY,
}


class _FakeSearchService:
    """Records the searches and returns a fixed list of messages."""

    def __init__(self, messages: list[str] | None = None, fail: bool = False) -> None:
        self._messages = messages if messages is not None else ["intro", "Padaria Central"]
        self._fail = fail
        self.calls: list[tuple[HistoryChannel, str, str]] = []

    async def search(
        self, channel: HistoryChannel, user_key: str, question: str
    ) -> list[str]:
        self.calls.append((channel, user_key, question))
        if self._fail:
            raise OpenIaException("OpenAI request failed with internal detail")
        return self._messages


class _FakeEvolutionClient:
    """Records every message sent through the EvolutionAPI."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str, str]] = []

    async def send_text(self, instance: str, api_key: str, number: str, text: str) -> bool:
        self.sent.append((instance, api_key, number, text))
        return True


def _client(search: _FakeSearchService, evolution: _FakeEvolutionClient) -> TestClient:
    service = WhatsAppMessageService(search, evolution, InMemoryProcessedMessageRegistry())
    app = create_app()
    app.dependency_overrides[get_whatsapp_message_service] = lambda: service
    return TestClient(app)


def _webhook(**key_changes: Any) -> dict[str, Any]:
    body = copy.deepcopy(SPEC_WEBHOOK)
    body["data"]["key"].update(key_changes)
    return body


def _assert_acknowledged(response: Any) -> None:
    assert response.status_code == 200
    assert response.json() == {
        "status_code": 200,
        "message": "Webhook received",
        "errors": [],
    }


def test_should_acknowledge_spec_webhook_and_send_one_message_per_answer_item() -> None:
    # Arrange
    search = _FakeSearchService(["intro", "Padaria Central", "Café São João"])
    evolution = _FakeEvolutionClient()
    client = _client(search, evolution)

    # Act
    response = client.post("/whatsapp", json=SPEC_WEBHOOK)

    # Assert
    _assert_acknowledged(response)
    assert search.calls == [(HistoryChannel.WHATSAPP, "553598509829", "Paz do semhor")]
    assert evolution.sent == [
        ("teste01", API_KEY, "553598509829", "intro"),
        ("teste01", API_KEY, "553598509829", "Padaria Central"),
        ("teste01", API_KEY, "553598509829", "Café São João"),
    ]


def test_should_not_expose_sensitive_data_in_the_response() -> None:
    # Arrange
    client = _client(_FakeSearchService(), _FakeEvolutionClient())

    # Act
    response = client.post("/whatsapp", json=SPEC_WEBHOOK)

    # Assert
    assert API_KEY not in response.text
    assert "553598509829" not in response.text
    assert "Paz do semhor" not in response.text


def test_should_process_the_same_webhook_only_once() -> None:
    # Arrange
    search = _FakeSearchService(["Padaria Central"])
    evolution = _FakeEvolutionClient()
    client = _client(search, evolution)

    # Act
    first = client.post("/whatsapp", json=SPEC_WEBHOOK)
    second = client.post("/whatsapp", json=SPEC_WEBHOOK)

    # Assert
    _assert_acknowledged(first)
    _assert_acknowledged(second)
    assert len(search.calls) == 1
    assert len(evolution.sent) == 1


def test_should_acknowledge_ignored_webhooks_without_processing() -> None:
    # Arrange
    search = _FakeSearchService()
    evolution = _FakeEvolutionClient()
    client = _client(search, evolution)
    other_event = {**_webhook(id="ID-EVENT"), "event": "messages.update"}
    no_text = _webhook(id="ID-NO-TEXT")
    no_text["data"]["message"] = {"imageMessage": {}}
    webhooks = [
        _webhook(id="ID-FROM-ME", fromMe=True),
        _webhook(id="ID-GROUP", remoteJid="120363000000000000@g.us"),
        other_event,
        no_text,
    ]

    # Act
    responses = [client.post("/whatsapp", json=webhook) for webhook in webhooks]

    # Assert
    for response in responses:
        _assert_acknowledged(response)
    assert search.calls == []
    assert evolution.sent == []


def test_should_acknowledge_and_send_friendly_message_when_search_fails() -> None:
    # Arrange
    search = _FakeSearchService(fail=True)
    evolution = _FakeEvolutionClient()
    client = _client(search, evolution)

    # Act
    response = client.post("/whatsapp", json=SPEC_WEBHOOK)

    # Assert: the failure stays in background; the user gets one friendly reply.
    _assert_acknowledged(response)
    assert len(search.calls) == 1
    assert len(evolution.sent) == 1
    instance, api_key, number, text = evolution.sent[0]
    assert (instance, api_key, number) == ("teste01", API_KEY, "553598509829")
    assert text in FRIENDLY_ERROR_MESSAGES


def test_should_reject_webhook_without_message_key() -> None:
    # Arrange
    search = _FakeSearchService()
    evolution = _FakeEvolutionClient()
    client = _client(search, evolution)
    body = copy.deepcopy(SPEC_WEBHOOK)
    del body["data"]["key"]

    # Act
    response = client.post("/whatsapp", json=body)

    # Assert
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/json")
    assert search.calls == []
    assert evolution.sent == []
