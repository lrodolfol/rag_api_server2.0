"""PostgreSQL integration package.

Exposes the async semantic-cache repository (pgvector), the analytics-events
repository and the factory that opens a connection from the typed configuration.
"""

from app.infrastructure.postgres.analytics_repository import PostgresAnalyticsRepository
from app.infrastructure.postgres.client import open_postgres_connection
from app.infrastructure.postgres.semantic_cache_repository import (
    PostgresSemanticCacheRepository,
)

__all__ = [
    "PostgresAnalyticsRepository",
    "PostgresSemanticCacheRepository",
    "open_postgres_connection",
]
