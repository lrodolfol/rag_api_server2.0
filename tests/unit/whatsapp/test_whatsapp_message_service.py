"""Unit tests for :class:`WhatsAppMessageService` with mocked dependencies."""

import logging
from typing import Any
from unittest.mock import AsyncMock, call

import pytest

from app.application.whatsapp import WhatsAppMessageService
from app.domain import FRIENDLY_ERROR_MESSAGES, OpenIaException, WhatsAppSearchPayload
from app.infrastructure.message_dedup import InMemoryProcessedMessageRegistry
from app.infrastructure.redis import HistoryChannel

API_KEY = "test-evolution-api-key"
MESSAGE_ID = "AC3839886AD6C436B434B2FEDA6C70F5"
NUMBER = "553598509829"

Mocks = tuple[WhatsAppMessageService, AsyncMock, AsyncMock]


def _payload(
    *,
    event: str = "messages.upsert",
    from_me: bool = False,
    remote_jid: str = f"{NUMBER}@s.whatsapp.net",
    text: str | None = "onde comer?",
) -> WhatsAppSearchPayload:
    body: dict[str, Any] = {
        "event": event,
        "instance": "teste01",
        "apikey": API_KEY,
        "data": {
            "key": {"remoteJid": remote_jid, "fromMe": from_me, "id": MESSAGE_ID},
            "message": {"conversation": text},
        },
    }
    return WhatsAppSearchPayload.model_validate(body)


def _service(messages: list[str] | None = None) -> Mocks:
    search = AsyncMock()
    search.search.return_value = messages if messages is not None else ["a", "b"]
    client = AsyncMock()
    client.send_text.return_value = True
    service = WhatsAppMessageService(search, client, InMemoryProcessedMessageRegistry())
    return service, search, client


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        _payload(event="messages.update"),
        _payload(from_me=True),
        _payload(remote_jid="120363000000000000@g.us"),
        _payload(text=None),
    ],
    ids=["other_event", "from_me", "group", "no_text"],
)
async def test_should_not_accept_ignored_webhook(payload: WhatsAppSearchPayload) -> None:
    # Arrange
    service, _, _ = _service()

    # Act
    accepted = await service.accept(payload)

    # Assert
    assert accepted is False


@pytest.mark.asyncio
async def test_should_accept_new_message() -> None:
    # Arrange
    service, _, _ = _service()

    # Act
    accepted = await service.accept(_payload())

    # Assert
    assert accepted is True


@pytest.mark.asyncio
async def test_should_not_accept_duplicated_message_id(caplog: pytest.LogCaptureFixture) -> None:
    # Arrange
    service, _, _ = _service()
    await service.accept(_payload())

    # Act
    with caplog.at_level(logging.INFO):
        accepted = await service.accept(_payload())

    # Assert: only the 8-character id prefix reaches the log.
    assert accepted is False
    assert "duplicate_message" in caplog.text
    assert MESSAGE_ID[:8] in caplog.text
    assert MESSAGE_ID not in caplog.text


@pytest.mark.asyncio
async def test_should_search_on_whatsapp_channel_with_number_and_text() -> None:
    # Arrange
    service, search, _ = _service()

    # Act
    await service.process(_payload())

    # Assert
    search.search.assert_awaited_once_with(HistoryChannel.WHATSAPP, NUMBER, "onde comer?")


@pytest.mark.asyncio
async def test_should_send_each_message_in_order_with_payload_instance_and_apikey() -> None:
    # Arrange
    service, _, client = _service(["intro", "Padaria Central", "Café São João"])

    # Act
    await service.process(_payload())

    # Assert
    assert client.send_text.await_args_list == [
        call("teste01", API_KEY, NUMBER, "intro"),
        call("teste01", API_KEY, NUMBER, "Padaria Central"),
        call("teste01", API_KEY, NUMBER, "Café São João"),
    ]


@pytest.mark.asyncio
async def test_should_keep_sending_after_a_failed_send() -> None:
    # Arrange
    service, _, client = _service(["first", "second", "third"])
    client.send_text.side_effect = [False, True, True]

    # Act
    await service.process(_payload())

    # Assert
    sent = [sent_call.args[3] for sent_call in client.send_text.await_args_list]
    assert sent == ["first", "second", "third"]


@pytest.mark.asyncio
async def test_should_send_one_friendly_message_when_search_fails(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    service, search, client = _service()
    search.search.side_effect = OpenIaException("provider failure")

    # Act
    with caplog.at_level(logging.INFO):
        await service.process(_payload())

    # Assert: one friendly reply to the same instance/apikey/number; nothing else touched.
    client.send_text.assert_awaited_once()
    instance, api_key, number, text = client.send_text.await_args.args
    assert (instance, api_key, number) == ("teste01", API_KEY, NUMBER)
    assert text in FRIENDLY_ERROR_MESSAGES
    search.search.assert_awaited_once()
    assert "WhatsApp search failed" in caplog.text
    assert text not in caplog.text
    assert API_KEY not in caplog.text
    assert NUMBER not in caplog.text
    assert "onde comer?" not in caplog.text


@pytest.mark.asyncio
async def test_should_not_raise_when_search_and_friendly_send_fail(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    service, search, client = _service()
    search.search.side_effect = RuntimeError("unexpected")
    client.send_text.side_effect = RuntimeError("send failure")

    # Act
    with caplog.at_level(logging.ERROR):
        await service.process(_payload())

    # Assert: no exception propagated, both failures logged without sensitive data.
    client.send_text.assert_awaited_once()
    assert "WhatsApp friendly error send failed" in caplog.text
    assert API_KEY not in caplog.text
    assert NUMBER not in caplog.text
