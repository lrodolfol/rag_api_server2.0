"""In-memory registry of already processed WhatsApp message ids.

The EvolutionAPI may deliver the same webhook more than once, so each message
id (``data.key.id``) is remembered for a fixed TTL (5 minutes) and repeated
deliveries inside that window are reported as already seen.

State lives in process memory only: it is not shared between workers (accepted
limitation). A monotonic time source is injected to keep expiry deterministic
and unit-testable, and expired ids are purged on every call so the map does not
grow without bound.
"""

import asyncio
import time
from typing import Callable, Final

PROCESSED_MESSAGE_TTL_SECONDS: Final[int] = 5 * 60


class InMemoryProcessedMessageRegistry:
    """Remembers message ids for a TTL to detect duplicated deliveries."""

    def __init__(
        self,
        ttl_seconds: int = PROCESSED_MESSAGE_TTL_SECONDS,
        time_source: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl_seconds = ttl_seconds
        self._time_source = time_source
        self._expirations: dict[str, float] = {}
        self._lock = asyncio.Lock()

    def __len__(self) -> int:
        """Return how many ids are currently stored (expired ones included)."""
        return len(self._expirations)

    async def mark_if_new(self, message_id: str) -> bool:
        """Register ``message_id``; return ``False`` when it was seen within the TTL."""
        async with self._lock:
            now = self._time_source()
            self._purge_expired(now)
            if message_id in self._expirations:
                return False
            self._expirations[message_id] = now + self._ttl_seconds
            return True

    def _purge_expired(self, now: float) -> None:
        expired = [
            message_id
            for message_id, expires_at in self._expirations.items()
            if expires_at <= now
        ]
        for message_id in expired:
            del self._expirations[message_id]
