"""WhatsApp message orchestration.

Decides whether an EvolutionAPI webhook must be answered, deduplicates repeated
deliveries of the same message, runs the shared RAG pipeline and sends every
answer message back through the EvolutionAPI.

:meth:`WhatsAppMessageService.accept` is fast and runs inside the request, so the
webhook can be acknowledged immediately; :meth:`WhatsAppMessageService.process`
runs in background and never propagates errors: when the search fails, the user
receives one friendly error message instead of being left without an answer.
That message never goes through the search pipeline, so it is never stored in
the answer caches nor in the conversation history. The ``apikey``, the message
text, the answer and the sender number are never logged: at most an 8-character
prefix of the message id.
"""

from typing import Final

from app.application.search import SearchService
from app.domain import WhatsAppSearchPayload, pick_friendly_error_message
from app.domain.search import MESSAGES_UPSERT_EVENT
from app.infrastructure.evolution import EvolutionApiClient
from app.infrastructure.logging.logger import get_logger
from app.infrastructure.message_dedup import InMemoryProcessedMessageRegistry
from app.infrastructure.redis import HistoryChannel

LOGGED_MESSAGE_ID_LENGTH: Final[int] = 8

logger = get_logger(__name__)


class WhatsAppMessageService:
    """Answers WhatsApp messages received from the EvolutionAPI webhook."""

    def __init__(
        self,
        search_service: SearchService,
        evolution_client: EvolutionApiClient,
        message_registry: InMemoryProcessedMessageRegistry,
    ) -> None:
        self._search = search_service
        self._client = evolution_client
        self._registry = message_registry

    async def accept(self, payload: WhatsAppSearchPayload) -> bool:
        """Return whether the webhook is a new text message that must be answered."""
        if not payload.should_process:
            logger.info("WhatsApp webhook ignored: reason=%s", _skip_reason(payload))
            return False
        if not await self._registry.mark_if_new(payload.message_id):
            logger.info(
                "WhatsApp webhook ignored: reason=duplicate_message message_id=%s",
                _short_id(payload.message_id),
            )
            return False
        return True

    async def process(self, payload: WhatsAppSearchPayload) -> None:
        """Answer the message through the RAG pipeline and send each reply in order."""
        logger.info("WhatsApp message processing started")
        message_id = _short_id(payload.message_id)
        try:
            messages = await self._search.search(
                HistoryChannel.WHATSAPP, payload.number, payload.text or ""
            )
        except Exception:
            # Runs in background: nothing above would handle it, so log and warn the user.
            logger.exception("WhatsApp search failed: message_id=%s", message_id)
            await self._send_friendly_error(payload, message_id)
            return
        await self._send_all(payload, messages)
        logger.info(
            "WhatsApp message processed: message_id=%s replies=%s",
            message_id,
            len(messages),
        )

    async def _send_friendly_error(
        self, payload: WhatsAppSearchPayload, message_id: str
    ) -> None:
        # Last resort inside a background task: a failure here must never propagate.
        try:
            await self._send_all(payload, [pick_friendly_error_message()])
        except Exception as error:
            logger.error(
                "WhatsApp friendly error send failed: error=%s message_id=%s",
                type(error).__name__,
                message_id,
            )

    async def _send_all(
        self, payload: WhatsAppSearchPayload, messages: list[str]
    ) -> None:
        # A failed send is already logged by the client; keep sending the rest.
        api_key = payload.apikey.get_secret_value()
        for message in messages:
            await self._client.send_text(
                payload.instance, api_key, payload.number, message
            )


def _skip_reason(payload: WhatsAppSearchPayload) -> str:
    """Name the first rule that excludes the webhook from processing."""
    if payload.event != MESSAGES_UPSERT_EVENT:
        return "unsupported_event"
    if payload.data.key.from_me:
        return "from_me"
    if payload.is_group:
        return "group_message"
    return "no_text"


def _short_id(message_id: str) -> str:
    return message_id[:LOGGED_MESSAGE_ID_LENGTH]
