"""Unit tests for :class:`AnalyticsService` with a mocked repository."""

import hashlib
import hmac
import time
from unittest.mock import AsyncMock

import pytest
from pydantic import SecretStr

from app.application.analytics import AnalyticsService
from app.application.analytics.service import elapsed_ms
from app.domain import AnalyticsChannel, AnalyticsEvent, SearchOutcome
from app.infrastructure.redis import HistoryChannel

SALT = "test-salt"
PHONE = "5511999999999"


def _service() -> tuple[AnalyticsService, AsyncMock]:
    repository = AsyncMock()
    return AnalyticsService(repository=repository, user_hash_salt=SecretStr(SALT)), repository


def _saved_event(repository: AsyncMock) -> AnalyticsEvent:
    repository.save.assert_awaited_once()
    return repository.save.await_args.args[0]


def test_should_hash_user_key_with_salted_hmac_sha256() -> None:
    # Arrange
    service, _ = _service()
    expected = hmac.new(SALT.encode(), PHONE.encode(), hashlib.sha256).hexdigest()

    # Act
    user_hash = service.hash_user(PHONE)

    # Assert
    assert user_hash == expected
    assert PHONE not in user_hash


def test_should_produce_different_hash_for_different_salt() -> None:
    # Arrange
    service, _ = _service()
    other = AnalyticsService(repository=AsyncMock(), user_hash_salt=SecretStr("other-salt"))

    # Act / Assert
    assert service.hash_user(PHONE) != other.hash_user(PHONE)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("channel", "expected"),
    [
        (HistoryChannel.WHATSAPP, AnalyticsChannel.WHATSAPP),
        (HistoryChannel.ONLINE, AnalyticsChannel.ONLINE),
    ],
)
async def test_should_map_history_channel_to_analytics_channel(
    channel: HistoryChannel, expected: AnalyticsChannel
) -> None:
    # Arrange
    service, repository = _service()

    # Act
    await service.record(channel, PHONE, SearchOutcome.RAG, started_at=time.perf_counter())

    # Assert
    assert _saved_event(repository).channel == expected


@pytest.mark.asyncio
async def test_should_save_event_with_outcome_category_and_results() -> None:
    # Arrange
    service, repository = _service()

    # Act
    await service.record(
        HistoryChannel.WHATSAPP,
        PHONE,
        SearchOutcome.RAG,
        started_at=time.perf_counter(),
        results_count=2,
        category="alimentacao",
    )

    # Assert
    event = _saved_event(repository)
    assert event.outcome == SearchOutcome.RAG
    assert event.category == "alimentacao"
    assert event.results_count == 2
    assert event.user_hash == service.hash_user(PHONE)
    assert event.occurred_at.tzinfo is not None


@pytest.mark.asyncio
async def test_should_measure_latency_from_started_at() -> None:
    # Arrange
    service, repository = _service()
    started_at = time.perf_counter() - 1.5

    # Act
    await service.record(HistoryChannel.ONLINE, "ABC123", SearchOutcome.EXACT_CACHE, started_at=started_at)

    # Assert
    assert _saved_event(repository).latency_ms >= 1500


@pytest.mark.asyncio
async def test_should_not_save_invalid_event() -> None:
    # Arrange
    service, repository = _service()

    # Act
    await service.record(
        HistoryChannel.ONLINE,
        "ABC123",
        SearchOutcome.RAG,
        started_at=time.perf_counter(),
        results_count=-1,
    )

    # Assert
    repository.save.assert_not_awaited()


def test_should_never_return_negative_elapsed_ms() -> None:
    # Act
    elapsed = elapsed_ms(time.perf_counter() + 10)

    # Assert
    assert elapsed == 0
