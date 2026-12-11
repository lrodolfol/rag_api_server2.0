"""Asynchronous PostgreSQL repository for usage-analytics events.

Inserts one row per :class:`AnalyticsEvent` in the configured table. The table
name is composed with :class:`psycopg.sql.Identifier`; every value is a query
parameter.

Analytics are never a dependency of the search flow: database failures are
logged and ignored. The user hash is never logged.
"""

from typing import Final

import psycopg
from psycopg import sql

from app.domain import AnalyticsEvent
from app.infrastructure.config import AnalyticsConfig, PostgresConfig
from app.infrastructure.logging.logger import get_logger
from app.infrastructure.postgres.client import open_postgres_connection

logger = get_logger(__name__)

INSERT_EVENT_SQL: Final[sql.SQL] = sql.SQL(
    """
    INSERT INTO {table} (
        id, occurred_at, channel, user_hash, outcome, category,
        results_count, latency_ms
    ) VALUES (
        %(id)s, %(occurred_at)s, %(channel)s, %(user_hash)s, %(outcome)s,
        %(category)s, %(results_count)s, %(latency_ms)s
    )
    """
)


class PostgresAnalyticsRepository:
    """Async repository persisting analytics events in PostgreSQL."""

    def __init__(
        self, postgres_config: PostgresConfig, analytics_config: AnalyticsConfig
    ) -> None:
        self._postgres_config = postgres_config
        self._insert_query = INSERT_EVENT_SQL.format(
            table=sql.Identifier(analytics_config.table)
        )

    async def save(self, event: AnalyticsEvent) -> None:
        """Persist ``event``; failures are logged and never raised."""
        try:
            async with await open_postgres_connection(self._postgres_config) as connection:
                await connection.execute(self._insert_query, _to_params(event))
        except psycopg.Error:
            logger.exception(
                "Failed to store analytics event (channel='%s', outcome='%s')",
                event.channel.value,
                event.outcome.value,
            )


def _to_params(event: AnalyticsEvent) -> dict:
    return {
        "id": event.id,
        "occurred_at": event.occurred_at,
        "channel": event.channel.value,
        "user_hash": event.user_hash,
        "outcome": event.outcome.value,
        "category": event.category,
        "results_count": event.results_count,
        "latency_ms": event.latency_ms,
    }
