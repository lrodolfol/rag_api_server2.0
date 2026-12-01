"""Integration test: the full Evolution API webhook is parsed by the domain model.

Uses the complete example webhook of the feature spec (including
``messageContextInfo`` and other fields the flow does not need) to make sure
extra fields are ignored and the relevant data is extracted. The ``apikey`` is
replaced by a placeholder so no real credential lives in the test suite.
"""

import json

from app.domain import WhatsAppSearchPayload

SPEC_WEBHOOK = """
{
  "event": "messages.upsert",
  "instance": "teste01",
  "data": {
    "key": {
      "remoteJid": "553598509829@s.whatsapp.net",
      "remoteJidAlt": "553598509829@s.whatsapp.net",
      "fromMe": false,
      "id": "AC3839886AD6C436B434B2FEDA6C70F5",
      "participant": "",
      "addressingMode": "lid"
    },
    "pushName": "Rodolfo",
    "status": "DELIVERY_ACK",
    "message": {
      "conversation": "Paz do semhor",
      "messageContextInfo": {
        "threadId": [],
        "deviceListMetadata": {
          "senderKeyIndexes": [],
          "recipientKeyIndexes": [],
          "senderKeyHash": {"0": 95, "1": 226, "2": 126, "3": 177, "4": 172},
          "senderTimestamp": {"low": 1795910462, "high": 0, "unsigned": true},
          "recipientKeyHash": {"0": 8, "1": 116, "2": 214, "3": 231, "4": 219},
          "recipientTimestamp": {"low": 1795966924, "high": 0, "unsigned": true}
        },
        "deviceListMetadataVersion": 2,
        "messageSecret": {"0": 217, "1": 60, "2": 192, "3": 75, "4": 181}
      }
    },
    "messageType": "conversation",
    "messageTimestamp": 1795975697,
    "instanceId": "f9b1af4c-eef6-423f-8279-297a67820a45",
    "source": "android"
  },
  "destination": "http://host.docker.internal:8000/health2",
  "date_time": "2026-11-29T15:08:18.020Z",
  "sender": "553591743986@s.whatsapp.net",
  "server_url": "http://localhost:3030",
  "apikey": "test-evolution-api-key"
}
"""


def test_should_parse_full_evolution_api_webhook_from_spec() -> None:
    # Arrange
    payload = json.loads(SPEC_WEBHOOK)

    # Act
    model = WhatsAppSearchPayload.model_validate(payload)

    # Assert
    assert model.text == "Paz do semhor"
    assert model.number == "553598509829"
    assert model.message_id == "AC3839886AD6C436B434B2FEDA6C70F5"
    assert model.instance == "teste01"
    assert model.apikey.get_secret_value() == "test-evolution-api-key"
    assert model.should_process is True


def test_should_parse_full_evolution_api_webhook_from_raw_json() -> None:
    # Act
    model = WhatsAppSearchPayload.model_validate_json(SPEC_WEBHOOK)

    # Assert
    assert model.should_process is True
    assert "test-evolution-api-key" not in repr(model)
