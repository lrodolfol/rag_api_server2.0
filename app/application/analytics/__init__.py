"""Analytics package.

Exposes the service that records one anonymized usage event per chat/WhatsApp
message for the business dashboard.
"""

from app.application.analytics.service import AnalyticsService

__all__ = ["AnalyticsService"]
