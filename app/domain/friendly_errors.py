"""Friendly error messages for end users.

When the online chat or WhatsApp flow fails, the end user receives one of these
messages instead of a technical one. They never describe the error nor how to
fix it, and one is picked at random so the answer does not feel canned. These
messages are never stored in the answer caches nor in the conversation history.
"""

from random import choice
from typing import Final

FRIENDLY_ERROR_MESSAGES: Final[tuple[str, ...]] = (
    "Parece que tivemos um erro inesperado. Por favor, tente novamente mais tarde.",
    "Estamos enfrentando dificuldades técnicas no momento. Por favor, tente novamente em alguns minutos.",
    "Eita, algo deu errado. Por favor, tente novamente mais tarde.",
    "Hmm, parece que houve um problema. Por favor, tente novamente mais tarde.",
    "Aff, algo não funcionou como esperado. Por favor, tente novamente mais tarde.",
)


def pick_friendly_error_message() -> str:
    """Return one of the friendly error messages, chosen at random."""
    return choice(FRIENDLY_ERROR_MESSAGES)
