"""EvolutionAPI HTTP client.

Sends text messages through ``POST {base_url}/message/sendText/{instance}``.
Only the host comes from configuration; the path is fixed here. A new
:class:`httpx.AsyncClient` is opened per operation, mirroring the per-operation
PostgreSQL connection pattern.

Failures (non-2xx status, timeout, connection errors) are logged and reported as
``False``: they never propagate to the caller. The ``apikey``, the number, the
message text and the response body are never logged.
"""

import logging
from typing import Final

import httpx

from app.infrastructure.config import EvolutionApiConfig

SEND_TEXT_PATH: Final[str] = "/message/sendText/{instance}"

logger = logging.getLogger(__name__)


class EvolutionApiClient:
    """Sends WhatsApp text messages through the EvolutionAPI."""

    def __init__(
        self,
        config: EvolutionApiConfig,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = config.base_url.rstrip("/")
        self._timeout_seconds = config.timeout_seconds
        self._transport = transport

    async def send_text(
        self, instance: str, api_key: str, number: str, text: str
    ) -> bool:
        """Send ``text`` to ``number``; return ``True`` when the API answers 2xx."""
        try:
            response = await self._post_text(instance, api_key, number, text)
        except httpx.HTTPError as error:
            logger.error(
                "EvolutionAPI send failed: error=%s instance=%s",
                type(error).__name__,
                instance,
            )
            return False
        if not response.is_success:
            logger.error(
                "EvolutionAPI send rejected: status=%s instance=%s",
                response.status_code,
                instance,
            )
            return False
        return True

    async def _post_text(
        self, instance: str, api_key: str, number: str, text: str
    ) -> httpx.Response:
        async with httpx.AsyncClient(
            timeout=self._timeout_seconds, transport=self._transport
        ) as client:
            return await client.post(
                self._build_url(instance),
                headers={"Content-Type": "application/json", "apikey": api_key},
                json={"number": number, "text": text},
            )

    def _build_url(self, instance: str) -> str:
        return self._base_url + SEND_TEXT_PATH.format(instance=instance)
