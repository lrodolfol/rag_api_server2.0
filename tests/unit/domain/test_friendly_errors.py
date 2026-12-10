"""Unit tests for the friendly error messages catalog."""

import pytest

from app.domain import friendly_errors
from app.domain.friendly_errors import (
    FRIENDLY_ERROR_MESSAGES,
    pick_friendly_error_message,
)

EXPECTED_MESSAGES = (
    "Parece que tivemos um erro inesperado. Por favor, tente novamente mais tarde.",
    "Estamos enfrentando dificuldades técnicas no momento. Por favor, tente novamente em alguns minutos.",
    "Eita, algo deu errado. Por favor, tente novamente mais tarde.",
    "Hmm, parece que houve um problema. Por favor, tente novamente mais tarde.",
    "Aff, algo não funcionou como esperado. Por favor, tente novamente mais tarde.",
)


def test_should_hold_the_five_required_messages() -> None:
    assert FRIENDLY_ERROR_MESSAGES == EXPECTED_MESSAGES


def test_should_be_exported_by_the_domain_package() -> None:
    from app import domain

    assert domain.FRIENDLY_ERROR_MESSAGES is FRIENDLY_ERROR_MESSAGES
    assert domain.pick_friendly_error_message is pick_friendly_error_message


def test_should_always_pick_a_catalog_message() -> None:
    picked = {pick_friendly_error_message() for _ in range(200)}

    assert picked <= set(FRIENDLY_ERROR_MESSAGES)
    assert len(picked) > 1


@pytest.mark.parametrize("message", EXPECTED_MESSAGES)
def test_should_return_the_message_chosen_at_random(
    monkeypatch: pytest.MonkeyPatch, message: str
) -> None:
    monkeypatch.setattr(friendly_errors, "choice", lambda _: message)

    assert pick_friendly_error_message() == message
