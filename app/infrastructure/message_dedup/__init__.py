"""In-memory message deduplication package.

Exposes the registry that detects repeated webhook deliveries of the same
WhatsApp message id within a 5-minute TTL.
"""

from app.infrastructure.message_dedup.registry import (
    PROCESSED_MESSAGE_TTL_SECONDS,
    InMemoryProcessedMessageRegistry,
)

__all__ = [
    "PROCESSED_MESSAGE_TTL_SECONDS",
    "InMemoryProcessedMessageRegistry",
]
