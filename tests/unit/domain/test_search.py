"""Unit tests for the search payload domain models."""

from typing import Any

import pytest
from pydantic import ValidationError

from app.domain import OnlineChatSearchPayload, WhatsAppSearchPayload


def _webhook(**overrides: Any) -> dict[str, Any]:
    """Build a minimal Evolution API webhook, overriding ``data.key``/``message``."""
    key = {
        "remoteJid": "5535999999999@s.whatsapp.net",
        "fromMe": False,
        "id": "AC3839886AD6C436B434B2FEDA6C70F5",
        **overrides.pop("key", {}),
    }
    data: dict[str, Any] = {"key": key, "message": {"conversation": "onde comer?"}}
    if "message" in overrides:
        data["message"] = overrides.pop("message")
    return {
        "event": "messages.upsert",
        "instance": "teste01",
        "apikey": "evolution-api-key",
        "data": data,
        **overrides,
    }


def test_should_extract_whatsapp_text_message_data() -> None:
    # Arrange
    payload = _webhook(message={"conversation": "  onde comer?  "})

    # Act
    model = WhatsAppSearchPayload.model_validate(payload)

    # Assert
    assert model.text == "onde comer?"
    assert model.number == "5535999999999"
    assert model.message_id == "AC3839886AD6C436B434B2FEDA6C70F5"
    assert model.instance == "teste01"
    assert model.apikey.get_secret_value() == "evolution-api-key"
    assert model.is_group is False
    assert model.should_process is True


def test_should_extract_whatsapp_extended_text_message() -> None:
    # Arrange
    payload = _webhook(
        message={
            "extendedTextMessage": {
                "text": "  onde comer?  ",
                "contextInfo": {"stanzaId": "ABC123"},
            }
        }
    )

    # Act
    model = WhatsAppSearchPayload.model_validate(payload)

    # Assert
    assert model.text == "onde comer?"
    assert model.should_process is True


def test_should_prefer_conversation_over_extended_text() -> None:
    # Arrange
    payload = _webhook(
        message={
            "conversation": "texto simples",
            "extendedTextMessage": {"text": "texto estendido"},
        }
    )

    # Act
    model = WhatsAppSearchPayload.model_validate(payload)

    # Assert
    assert model.text == "texto simples"


def test_should_take_whatsapp_number_from_alt_jid_when_sender_is_lid() -> None:
    # Arrange
    payload = _webhook(
        key={
            "remoteJid": "123456789012345@lid",
            "remoteJidAlt": "5535988887777@s.whatsapp.net",
        }
    )

    # Act
    model = WhatsAppSearchPayload.model_validate(payload)

    # Assert
    assert model.number == "5535988887777"


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"event": "messages.update"}, id="other-event"),
        pytest.param({"key": {"fromMe": True}}, id="from-me"),
        pytest.param({"key": {"remoteJid": "120363000000@g.us"}}, id="group"),
        pytest.param({"message": None}, id="without-message"),
        pytest.param({"message": {}}, id="without-conversation"),
        pytest.param({"message": {"conversation": ""}}, id="empty-text"),
        pytest.param({"message": {"conversation": "   "}}, id="blank-text"),
        pytest.param(
            {"message": {"extendedTextMessage": {}}}, id="extended-without-text"
        ),
        pytest.param(
            {"message": {"extendedTextMessage": {"text": "  "}}},
            id="extended-blank-text",
        ),
    ],
)
def test_should_not_process_ignored_whatsapp_webhooks(
    overrides: dict[str, Any],
) -> None:
    # Arrange
    payload = _webhook(**overrides)

    # Act
    model = WhatsAppSearchPayload.model_validate(payload)

    # Assert
    assert model.should_process is False


def test_should_flag_whatsapp_group_message() -> None:
    # Arrange
    payload = _webhook(key={"remoteJid": "120363000000@g.us"})

    # Act
    model = WhatsAppSearchPayload.model_validate(payload)

    # Assert
    assert model.is_group is True


@pytest.mark.parametrize("missing", ["instance", "apikey", "data"])
def test_should_reject_whatsapp_webhook_without_required_field(missing: str) -> None:
    # Arrange
    payload = _webhook()
    del payload[missing]

    # Act / Assert
    with pytest.raises(ValidationError):
        WhatsAppSearchPayload.model_validate(payload)


def test_should_reject_whatsapp_webhook_without_message_key() -> None:
    # Arrange
    payload = _webhook()
    del payload["data"]["key"]

    # Act / Assert
    with pytest.raises(ValidationError):
        WhatsAppSearchPayload.model_validate(payload)


def test_should_reject_whatsapp_webhook_with_empty_instance() -> None:
    # Arrange
    payload = _webhook(instance="")

    # Act / Assert
    with pytest.raises(ValidationError):
        WhatsAppSearchPayload.model_validate(payload)


def test_should_mask_whatsapp_apikey_in_repr() -> None:
    # Arrange
    model = WhatsAppSearchPayload.model_validate(_webhook())

    # Act
    representation = repr(model)

    # Assert
    assert "evolution-api-key" not in representation
    assert "evolution-api-key" not in str(model)


def test_should_accept_valid_online_chat_payload() -> None:
    # Arrange
    payload = {
        "message": "onde posso comer?",
        "user_code": "4567895465",
        "user_ip": "200.148.12.188",
    }

    # Act
    model = OnlineChatSearchPayload.model_validate(payload)

    # Assert
    assert model.message == "onde posso comer?"
    assert str(model.user_ip) == "200.148.12.188"


def test_should_reject_online_chat_with_invalid_ip() -> None:
    # Arrange
    payload = {
        "message": "ola",
        "user_code": "4567895465",
        "user_ip": "not-an-ip",
    }

    # Act / Assert
    with pytest.raises(ValidationError):
        OnlineChatSearchPayload.model_validate(payload)


def test_should_reject_online_chat_with_empty_message() -> None:
    # Arrange
    payload = {"message": "", "user_code": "4567895465", "user_ip": "200.148.12.188"}

    # Act / Assert
    with pytest.raises(ValidationError):
        OnlineChatSearchPayload.model_validate(payload)
