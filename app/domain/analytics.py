"""Usage-analytics domain models.

Every chat or WhatsApp message produces one :class:`AnalyticsEvent`, used only
for business metrics (questions per channel, unique users, cache usage, "not
found" rate). The event never carries the question text nor the raw user key:
``user_hash`` is an anonymized identifier that still allows counting unique
users per channel.
"""

from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class AnalyticsChannel(str, Enum):
    """Channel a message arrived from."""

    WHATSAPP = "whatsapp"
    ONLINE = "online"


class SearchOutcome(str, Enum):
    """How a message was answered by the search flow."""

    SHORT = "short"  # content-less message, answered with a hint
    GREETING = "greeting"  # greeting/thanks only, answered without the pipeline
    EXACT_CACHE = "exact_cache"  # answered from the exact-match cache
    SEMANTIC_CACHE = "semantic_cache"  # answered from the semantic cache
    RAG = "rag"  # answered by the full RAG pipeline
    ERROR = "error"  # the search failed


class AnalyticsEvent(BaseModel):
    """Immutable record of one answered (or failed) message."""

    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime
    channel: AnalyticsChannel
    user_hash: str = Field(min_length=1)
    outcome: SearchOutcome
    # Category slug the question was classified into (only for the RAG outcome).
    category: str | None = Field(default=None, min_length=1)
    # Items in the answer; 0 means the client received a "not found" message.
    results_count: int = Field(ge=0)
    latency_ms: int = Field(ge=0)
