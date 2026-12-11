"""Unit tests for :class:`PostgresAnalyticsRepository` with a fake connection."""

import logging
from datetime import UTC, datetime
from typing import Any, Self
from uuid import UUID

import psycopg
import pytest

from app.domain import AnalyticsChannel, AnalyticsEvent, SearchOutcome
from app.infrastructure.config import AnalyticsConfig, PostgresConfig
from app.infrastructure.postgres import PostgresAnalyticsRepository
from app.infrastructure.postgres import analytics_repository as module

EVENT_ID = UUID("12345678-1234-5678-1234-567812345678")
OCCURRED_AT = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
USER_HASH = "a" * 64
POSTGRES_CONFIG = PostgresConfig(
    host="localhost", port=5432, database="rag_auth", user="rag_api_user", password="pw"
)
ANALYTICS_CONFIG = AnalyticsConfig(table="analytics_events", user_hash_salt="salt")


class FakeConnection:
    """Async connection double; ``error`` is raised on execute when set."""

    def __init__(self) -> None:
        self.error: psycopg.Error | None = None
        self.executed: list[tuple[Any, dict[str, Any]]] = []

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def execute(self, query: Any, params: dict[str, Any]) -> None:
        if self.error is not None:
            raise self.error
        self.executed.append((query, params))


def _patch_connection(monkeypatch: pytest.MonkeyPatch, connection: FakeConnection) -> None:
    async def _open(_: PostgresConfig) -> FakeConnection:
        return connection

    monkeypatch.setattr(module, "open_postgres_connection", _open)


def _event(category: str | None = "alimentacao") -> AnalyticsEvent:
    return AnalyticsEvent(
        id=EVENT_ID,
        occurred_at=OCCURRED_AT,
        channel=AnalyticsChannel.WHATSAPP,
        user_hash=USER_HASH,
        outcome=SearchOutcome.RAG,
        category=category,
        results_count=3,
        latency_ms=1250,
    )


def _repository() -> PostgresAnalyticsRepository:
    return PostgresAnalyticsRepository(POSTGRES_CONFIG, ANALYTICS_CONFIG)


@pytest.mark.asyncio
async def test_should_insert_event_fields_as_params(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    connection = FakeConnection()
    _patch_connection(monkeypatch, connection)

    # Act
    await _repository().save(_event())

    # Assert
    [(_, params)] = connection.executed
    assert params == {
        "id": EVENT_ID,
        "occurred_at": OCCURRED_AT,
        "channel": "whatsapp",
        "user_hash": USER_HASH,
        "outcome": "rag",
        "category": "alimentacao",
        "results_count": 3,
        "latency_ms": 1250,
    }


@pytest.mark.asyncio
async def test_should_insert_into_configured_table(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    connection = FakeConnection()
    _patch_connection(monkeypatch, connection)

    # Act
    await _repository().save(_event())

    # Assert
    [(query, _)] = connection.executed
    rendered = repr(query)
    assert "INSERT INTO" in rendered
    assert "analytics_events" in rendered


@pytest.mark.asyncio
async def test_should_send_null_category_when_event_has_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    connection = FakeConnection()
    _patch_connection(monkeypatch, connection)

    # Act
    await _repository().save(_event(category=None))

    # Assert
    [(_, params)] = connection.executed
    assert params["category"] is None


@pytest.mark.asyncio
async def test_should_log_and_not_raise_when_database_fails(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    connection = FakeConnection()
    connection.error = psycopg.OperationalError("connection refused")
    _patch_connection(monkeypatch, connection)

    # Act
    with caplog.at_level(logging.ERROR):
        await _repository().save(_event())

    # Assert
    assert "Failed to store analytics event" in caplog.text
    assert USER_HASH not in caplog.text
