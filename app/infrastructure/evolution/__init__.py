"""EvolutionAPI (WhatsApp gateway) integration package.

Exposes the async HTTP client that sends text messages back to WhatsApp users.
"""

from app.infrastructure.evolution.client import EvolutionApiClient

__all__ = ["EvolutionApiClient"]
