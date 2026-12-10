"""Global API exception handlers.

Translate the domain exceptions (and any otherwise-unhandled error) into the
standard :class:`ApiResponse` envelope, so clients always receive the same
``status_code``/``message``/``errors`` shape.

Client-facing errors (:class:`InappropriateContentError`,
:class:`RateLimitError`) keep their safe, human-readable message.
:class:`AuthenticationError` (missing or invalid ``x-api-key``) always maps to
a generic 401 that never says whether the key was absent or wrong. Every other
domain error and any unexpected exception are surfaced as a single generic
message: stack traces, provider payloads and other internal details are logged
server-side but never exposed to the client (see ``security.md`` and
``error-handling.md``).

On the online-chat route (``/chat``) the generic 500 message and the payload
validation error (422) carry a random friendly message for the end user
instead (:func:`pick_friendly_error_message`); the status, the envelope and the
technical ``errors`` code stay the same. Every other route keeps the generic
English message and FastAPI's default 422 body.
"""

from typing import Final

from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.patterns.response import ApiResponse
from app.domain import (
    AuthenticationError,
    DomainError,
    InappropriateContentError,
    RateLimitError,
    pick_friendly_error_message,
)
from app.infrastructure.logging.logger import get_logger

logger = get_logger(__name__)

INTERNAL_ERROR_MESSAGE: Final[str] = "An unexpected error occurred."
INTERNAL_ERROR_CODE: Final[str] = "internal_error"
UNAUTHORIZED_MESSAGE: Final[str] = "Unauthorized"
UNAUTHORIZED_CODE: Final[str] = "unauthorized"
VALIDATION_ERROR_CODE: Final[str] = "validation_error"
CHAT_PATH: Final[str] = "/chat"


def _is_chat_request(request: Request) -> bool:
    """Return whether the request targets the online-chat route."""
    return request.url.path == CHAT_PATH


def _internal_error_message(request: Request) -> str:
    """Pick the 500 message: friendly on the chat route, generic elsewhere."""
    if _is_chat_request(request):
        return pick_friendly_error_message()
    return INTERNAL_ERROR_MESSAGE


def _envelope(status_code: int, message: str, error_code: str) -> JSONResponse:
    """Build a JSON response wrapping the standard API envelope."""
    body = ApiResponse(status_code=status_code, message=message, errors=[error_code])
    return JSONResponse(status_code=status_code, content=body.model_dump())


async def _handle_inappropriate_content(
    _: Request, exception: InappropriateContentError
) -> JSONResponse:
    """Return a 400 envelope for content rejected by moderation."""
    return _envelope(
        status.HTTP_400_BAD_REQUEST, str(exception), "inappropriate_content"
    )


async def _handle_rate_limit(_: Request, exception: RateLimitError) -> JSONResponse:
    """Return a 429 envelope when a caller exceeds the allowed message limit."""
    return _envelope(
        status.HTTP_429_TOO_MANY_REQUESTS, str(exception), "rate_limit_exceeded"
    )


async def _handle_authentication_error(
    _: Request, exception: AuthenticationError
) -> JSONResponse:
    """Return a generic 401 envelope for requests without a valid API key."""
    return _envelope(
        status.HTTP_401_UNAUTHORIZED, UNAUTHORIZED_MESSAGE, UNAUTHORIZED_CODE
    )


async def _handle_domain_error(request: Request, exception: DomainError) -> JSONResponse:
    """Return a safe 500 envelope for infrastructure/provider domain failures."""
    logger.exception("Unhandled domain error reached the API boundary")
    return _envelope(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        _internal_error_message(request),
        INTERNAL_ERROR_CODE,
    )


async def _handle_unexpected_error(request: Request, exception: Exception) -> JSONResponse:
    """Return a safe 500 envelope for any otherwise-unhandled exception."""
    logger.exception("Unexpected error reached the API boundary")
    return _envelope(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        _internal_error_message(request),
        INTERNAL_ERROR_CODE,
    )


async def _handle_validation_error(
    request: Request, exception: RequestValidationError
) -> JSONResponse:
    """Return a friendly 422 envelope on the chat route; FastAPI's default elsewhere."""
    if not _is_chat_request(request):
        return await request_validation_exception_handler(request, exception)
    return _envelope(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        pick_friendly_error_message(),
        VALIDATION_ERROR_CODE,
    )


def register_exception_handlers(application: FastAPI) -> None:
    """Register the global exception handlers on the FastAPI application.

    Specific domain errors keep their user-safe message and status; every other
    domain error and any unexpected exception map to a generic 500 envelope.
    """
    application.add_exception_handler(
        InappropriateContentError, _handle_inappropriate_content
    )
    application.add_exception_handler(RateLimitError, _handle_rate_limit)
    application.add_exception_handler(
        RequestValidationError, _handle_validation_error
    )
    application.add_exception_handler(
        AuthenticationError, _handle_authentication_error
    )
    application.add_exception_handler(DomainError, _handle_domain_error)
    application.add_exception_handler(Exception, _handle_unexpected_error)
