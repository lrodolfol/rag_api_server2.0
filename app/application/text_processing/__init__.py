"""Text processing package.

Exposes the normalisation and chunking helpers used to prepare client text
before embeddings are generated, the short-message detector used to answer
content-less messages without calling the language model, and the greeting
classifier used to answer greeting/thanks-only messages the same way.
"""

from app.application.text_processing.message_classifier import (
    MessageCategory,
    MessageClassifierService,
)
from app.application.text_processing.message_validator import (
    MIN_MESSAGE_LETTERS,
    is_short_message,
)
from app.application.text_processing.text_processor import (
    CHUNK_OVERLAP,
    CHUNK_SEPARATORS,
    CHUNK_SIZE,
    generate_chunks,
    normalize_text,
)

__all__ = [
    "CHUNK_OVERLAP",
    "CHUNK_SEPARATORS",
    "CHUNK_SIZE",
    "MIN_MESSAGE_LETTERS",
    "MessageCategory",
    "MessageClassifierService",
    "generate_chunks",
    "is_short_message",
    "normalize_text",
]
