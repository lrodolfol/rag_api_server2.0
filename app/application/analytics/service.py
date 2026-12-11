"""Usage-analytics service.

Builds one :class:`AnalyticsEvent` per chat/WhatsApp message and hands it to
the repository. The user key (WhatsApp number or online ``user_code``) is never
stored: it is replaced by an HMAC-SHA256 keyed with a secret salt, which keeps
unique-user counts possible without exposing the original value.

Recording is best effort: it never raises, so analytics can never break the
answer sent to the user.
"""

import hashlib
import hmac
import time
from datetime import UTC, datetime
from typing import Final

from pydantic import SecretStr, ValidationError

from app.domain import AnalyticsChannel, AnalyticsEvent, SearchOutcome
from app.infrastructure.logging.logger import get_logger
from app.infrastructure.postgres import PostgresAnalyticsRepository
from app.infrastructure.redis import HistoryChannel

logger = get_logger(__name__)

_CHANNELS: Final[dict[HistoryChannel, AnalyticsChannel]] = {
    HistoryChannel.WHATSAPP: AnalyticsChannel.WHATSAPP,
    HistoryChannel.ONLINE: AnalyticsChannel.ONLINE,
}
_MILLISECONDS_PER_SECOND: Final[int] = 1000


class AnalyticsService:
    """Record anonymized usage events for the business dashboard."""

    def __init__(
        self, repository: PostgresAnalyticsRepository, user_hash_salt: SecretStr
    ) -> None:
        self._repository = repository
        self._salt = user_hash_salt.get_secret_value().encode()

    async def record(
        self,
        channel: HistoryChannel,
        user_key: str,
        outcome: SearchOutcome,
        *,
        started_at: float,
        results_count: int = 0,
        category: str | None = None,
    ) -> None:
        """Store the event of one message; ``started_at`` is a ``perf_counter`` value."""
        try:
            event = AnalyticsEvent(
                occurred_at=datetime.now(UTC),
                channel=_CHANNELS[channel],
                user_hash=self.hash_user(user_key),
                outcome=outcome,
                category=category,
                results_count=results_count,
                latency_ms=elapsed_ms(started_at),
            )
        except ValidationError:
            logger.exception("Invalid analytics event (outcome='%s')", outcome.value)
            return
        await self._repository.save(event)

    def hash_user(self, user_key: str) -> str:
        """Return the anonymized identifier of ``user_key`` (hex HMAC-SHA256)."""
        return hmac.new(self._salt, user_key.encode(), hashlib.sha256).hexdigest()


def elapsed_ms(started_at: float) -> int:
    """Milliseconds elapsed since ``started_at`` (a ``time.perf_counter`` value)."""
    return max(0, round((time.perf_counter() - started_at) * _MILLISECONDS_PER_SECOND))
