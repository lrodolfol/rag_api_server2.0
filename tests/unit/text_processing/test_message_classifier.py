"""Unit tests for the greeting/thanks classifier (no LLM involved)."""

import pytest

from app.application.text_processing.message_classifier import (
    GREETING_RESPONSES,
    GREETINGS,
    THANKS,
    THANKS_RESPONSES,
    MessageCategory,
    MessageClassifierService,
)

MIN_RESPONSES_PER_CATEGORY = 3


@pytest.fixture
def classifier() -> MessageClassifierService:
    return MessageClassifierService()


@pytest.mark.parametrize("message", GREETINGS)
def test_should_classify_every_greeting_expression(
    classifier: MessageClassifierService, message: str
) -> None:
    # Act
    result = classifier.classify(message)

    # Assert
    assert result is MessageCategory.GREETING


@pytest.mark.parametrize("message", THANKS)
def test_should_classify_every_thanks_expression(
    classifier: MessageClassifierService, message: str
) -> None:
    # Act
    result = classifier.classify(message)

    # Assert
    assert result is MessageCategory.THANKS


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Olá!!", MessageCategory.GREETING),
        ("OI", MessageCategory.GREETING),
        ("  bom dia  ", MessageCategory.GREETING),
        ("oi, bom dia", MessageCategory.GREETING),
        ("Tudo bem?", MessageCategory.GREETING),
        ("tudo bem", MessageCategory.GREETING),
        ("e aí", MessageCategory.GREETING),
        ("E AI!", MessageCategory.GREETING),
        ("como você está?", MessageCategory.GREETING),
        ("Como voce esta", MessageCategory.GREETING),
        ("hello", MessageCategory.GREETING),
        ("Oi 😀", MessageCategory.GREETING),
        ("oi\nboa noite", MessageCategory.GREETING),
        ("valeu!", MessageCategory.THANKS),
        ("Muito obrigado 🙏", MessageCategory.THANKS),
        ("obrigado pela ajuda", MessageCategory.THANKS),
        ("agradeço pela atenção", MessageCategory.THANKS),
        ("Agradeco pela atencao!", MessageCategory.THANKS),
        ("bye", MessageCategory.THANKS),
        ("oi, obrigado", MessageCategory.THANKS),
        ("Bom dia! Muito obrigada.", MessageCategory.THANKS),
    ],
)
def test_should_classify_message_variations(
    classifier: MessageClassifierService, message: str, expected: MessageCategory
) -> None:
    # Act
    result = classifier.classify(message)

    # Assert
    assert result is expected


@pytest.mark.parametrize(
    "message",
    [
        "",
        "   ",
        "...",
        "pizzaria",
        "oi, quero uma pizzaria",
        "bom dia, tem dentista no centro?",
        "obrigado, e mecânico?",
        "oiiii",
        "show",
        "oi 2",
        "ohi",
    ],
)
def test_should_not_classify_regular_message(
    classifier: MessageClassifierService, message: str
) -> None:
    # Act
    result = classifier.classify(message)

    # Assert
    assert result is None


@pytest.mark.parametrize(
    ("category", "responses"),
    [
        (MessageCategory.GREETING, GREETING_RESPONSES),
        (MessageCategory.THANKS, THANKS_RESPONSES),
    ],
)
def test_should_reply_with_a_response_of_the_category(
    classifier: MessageClassifierService,
    category: MessageCategory,
    responses: tuple[str, ...],
) -> None:
    # Act
    reply = classifier.reply_for(category)

    # Assert
    assert reply in responses
    assert len(responses) >= MIN_RESPONSES_PER_CATEGORY
