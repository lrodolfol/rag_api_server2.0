"""Integration tests: realistic registration text flowing through the real
LangChain splitter, end to end (normalisation + chunking)."""

import pytest

from app.application.text_processing import (
    CHUNK_SIZE,
    MessageCategory,
    MessageClassifierService,
    generate_chunks,
)

REGISTRATION_TEXT = """Padaria e Confeitaria Pão Quente



Horário de funcionamento: Seg a Sex: 08h ~ 19h

Formas de pagamento: dinheiro, pix e cartão de crédito

Estacionamento próprio


Site: www.exemplo.com.br
Categoria: economico
Delivery: Sim

Entrega gratuita em domicílio
"""


def test_should_chunk_realistic_registration_text() -> None:
    # Act
    chunks = generate_chunks(REGISTRATION_TEXT)

    # Assert
    assert chunks  # produced at least one chunk
    assert all(chunk.strip() for chunk in chunks)  # no empty chunk
    assert all(len(chunk) <= CHUNK_SIZE for chunk in chunks)


def test_should_drop_blank_lines_from_registration_text() -> None:
    # Act
    chunks = generate_chunks(REGISTRATION_TEXT)
    joined = "\n".join(chunks)

    # Assert
    assert "\n\n" not in joined  # blank lines were removed during normalisation
    assert "Delivery: Sim" in joined
    assert "Entrega gratuita em domicílio" in joined


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Olá, bom dia!", MessageCategory.GREETING),
        ("Muito obrigado pela ajuda 🙏", None),
        ("muito obrigado", MessageCategory.THANKS),
        ("Oi, tem pizzaria aberta agora?", None),
    ],
)
def test_should_classify_messages_through_public_package(
    message: str, expected: MessageCategory | None
) -> None:
    # Arrange
    classifier = MessageClassifierService()

    # Act
    result = classifier.classify(message)

    # Assert
    assert result is expected
    if expected is not None:
        assert classifier.reply_for(expected)
