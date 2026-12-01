"""WhatsApp package.

Exposes the service that filters, deduplicates and answers the WhatsApp
messages received from the EvolutionAPI webhook.
"""

from app.application.whatsapp.service import WhatsAppMessageService

__all__ = ["WhatsAppMessageService"]
