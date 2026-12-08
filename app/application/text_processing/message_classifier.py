"""Greeting/thanks detection for incoming chat messages.

Identifies messages made only of greetings (``"oi"``, ``"bom dia"``) or thanks
and farewells (``"obrigado"``, ``"bye"``) using only local string inspection,
so they can be answered without calling the language model.

Both the message and the known expressions are normalised the same way:
lower case, accents removed, punctuation/symbols/emojis replaced by spaces and
whitespace collapsed. A message is a greeting only when, once normalised, it is
entirely a sequence of known expressions. When any thanks expression is
present, the category is ``THANKS``; otherwise it is ``GREETING``.
"""

import random
import re
import unicodedata
from enum import Enum
from typing import Final


class MessageCategory(str, Enum):
    """Category of a message made only of greetings."""

    GREETING = "greeting"
    THANKS = "thanks"


GREETINGS: Final[tuple[str, ...]] = (
    "oi",
    "olá",
    "ola",
    "oii",
    "oiii",
    "e aí",
    "eae",
    "opa",
    "bom dia",
    "boa tarde",
    "boa noite",
    "tudo bem?",
    "como vai?",
    "como você está?",
    "tudo certo?",
    "tudo tranquilo?",
    "fala",
    "salve",
    "hello",
    "hi",
    "hey",
)

THANKS: Final[tuple[str, ...]] = (
    "obrigado",
    "obrigada",
    "muito obrigado",
    "muito obrigada",
    "valeu",
    "brigado",
    "brigada",
    "agradeço",
    "agradecido",
    "agradecida",
    "grato",
    "grata",
    "show, obrigado",
    "perfeito, obrigado",
    "obrigado pela ajuda",
    "agradeço pela atenção",
    "bye",
    "goodbye",
)

GREETING_RESPONSES: Final[tuple[str, ...]] = (
    "Olá! Me conta o que você está procurando que eu te ajudo a encontrar.",
    "Oi! Tudo bem? Diga o que você precisa e eu busco as melhores opções para você.",
    "Olá, que bom ter você por aqui! Qual serviço ou estabelecimento você procura?",
    "Oi! Estou pronto para ajudar. O que você gostaria de encontrar hoje?",
)

THANKS_RESPONSES: Final[tuple[str, ...]] = (
    "Por nada! Se precisar de mais alguma coisa, é só chamar.",
    "Eu que agradeço! Quando quiser buscar outro serviço, estou por aqui.",
    "Disponha! Foi um prazer ajudar. Volte sempre que precisar!",
    "Imagina! Se surgir outra dúvida, é só me mandar uma mensagem.",
)

_RESPONSES_BY_CATEGORY: Final[dict[MessageCategory, tuple[str, ...]]] = {
    MessageCategory.GREETING: GREETING_RESPONSES,
    MessageCategory.THANKS: THANKS_RESPONSES,
}


def _normalize(text: str) -> str:
    """Lower-case ``text``, strip accents, turn non-alphanumerics into spaces and collapse them."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    alphanumeric = "".join(char if char.isalnum() else " " for char in without_accents)
    return " ".join(alphanumeric.split())


def _build_alternation(expressions: tuple[str, ...]) -> str:
    """Build a regex alternation of normalised expressions, longest first."""
    normalized = {_normalize(expression) for expression in expressions}
    ordered = sorted(normalized, key=len, reverse=True)
    return "|".join(re.escape(expression) for expression in ordered)


_ALL_EXPRESSIONS: Final[str] = _build_alternation(GREETINGS + THANKS)
_ONLY_GREETINGS_PATTERN: Final[re.Pattern[str]] = re.compile(
    rf"^(?:{_ALL_EXPRESSIONS})(?: (?:{_ALL_EXPRESSIONS}))*$"
)
_THANKS_PATTERN: Final[re.Pattern[str]] = re.compile(rf"\b(?:{_build_alternation(THANKS)})\b")


class MessageClassifierService:
    """Classifies greeting-only messages and picks a canned reply for them."""

    def classify(self, message: str) -> MessageCategory | None:
        """Return the category when ``message`` is only greetings/thanks, otherwise ``None``."""
        normalized = _normalize(message)
        if not _ONLY_GREETINGS_PATTERN.match(normalized):
            return None
        if _THANKS_PATTERN.search(normalized):
            return MessageCategory.THANKS
        return MessageCategory.GREETING

    def reply_for(self, category: MessageCategory) -> str:
        """Return a random reply for ``category``."""
        return random.choice(_RESPONSES_BY_CATEGORY[category])
