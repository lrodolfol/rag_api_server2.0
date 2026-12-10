"""Unit tests for the global exception handlers.

The handlers are called directly with a minimal ASGI ``Request`` so the
route-dependent message choice is checked without the HTTP stack.
"""

import json

import pytest
from fastapi import Request
from fastapi.exceptions import RequestValidationError

from app.api.errors import handlers
from app.domain import FRIENDLY_ERROR_MESSAGES, VectorRepositoryError


def _request(path: str) -> Request:
    return Request({"type": "http", "method": "POST", "path": path, "headers": []})


def _body(response: object) -> dict[str, object]:
    return json.loads(response.body)  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/chat", True),
        ("/chatbot", False),
        ("/chat/extra", False),
        ("/companies", False),
        ("/whatsapp", False),
    ],
)
def test_should_identify_only_the_chat_route(path: str, expected: bool) -> None:
    assert handlers._is_chat_request(_request(path)) is expected


@pytest.mark.parametrize(
    "handler", [handlers._handle_domain_error, handlers._handle_unexpected_error]
)
@pytest.mark.asyncio
async def test_should_return_friendly_500_message_on_chat(handler: object) -> None:
    response = await handler(_request("/chat"), VectorRepositoryError("detail"))  # type: ignore[operator]

    body = _body(response)
    assert response.status_code == 500
    assert body["message"] in FRIENDLY_ERROR_MESSAGES
    assert body["errors"] == ["internal_error"]


@pytest.mark.parametrize(
    "handler", [handlers._handle_domain_error, handlers._handle_unexpected_error]
)
@pytest.mark.parametrize("path", ["/companies", "/whatsapp"])
@pytest.mark.asyncio
async def test_should_keep_generic_500_message_outside_chat(
    handler: object, path: str
) -> None:
    response = await handler(_request(path), RuntimeError("detail"))  # type: ignore[operator]

    body = _body(response)
    assert response.status_code == 500
    assert body["message"] == handlers.INTERNAL_ERROR_MESSAGE
    assert body["errors"] == ["internal_error"]


@pytest.mark.asyncio
async def test_should_return_friendly_422_envelope_on_chat() -> None:
    exception = RequestValidationError([{"loc": ("body", "message"), "msg": "x"}])

    response = await handlers._handle_validation_error(_request("/chat"), exception)

    body = _body(response)
    assert response.status_code == 422
    assert body["status_code"] == 422
    assert body["message"] in FRIENDLY_ERROR_MESSAGES
    assert body["errors"] == ["validation_error"]


@pytest.mark.asyncio
async def test_should_keep_default_422_body_outside_chat() -> None:
    exception = RequestValidationError([{"loc": ("body", "user_code"), "msg": "x"}])

    response = await handlers._handle_validation_error(
        _request("/companies"), exception
    )

    body = _body(response)
    assert response.status_code == 422
    assert "detail" in body
    assert "message" not in body
