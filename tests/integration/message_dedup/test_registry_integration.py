"""Integration tests: concurrent deliveries against the real in-memory registry.

Uses the default monotonic clock and real ``asyncio`` scheduling to verify that
the check-and-register step is atomic under concurrent webhook processing.
"""

import asyncio

import pytest

from app.infrastructure.message_dedup import InMemoryProcessedMessageRegistry

CONCURRENT_DELIVERIES = 50


@pytest.mark.asyncio
async def test_should_accept_exactly_one_of_concurrent_calls_with_same_id() -> None:
    # Arrange
    registry = InMemoryProcessedMessageRegistry()

    # Act
    results = await asyncio.gather(
        *(registry.mark_if_new("SAME_ID") for _ in range(CONCURRENT_DELIVERIES))
    )

    # Assert
    assert results.count(True) == 1
    assert results.count(False) == CONCURRENT_DELIVERIES - 1


@pytest.mark.asyncio
async def test_should_accept_each_distinct_id_under_concurrency() -> None:
    # Arrange
    registry = InMemoryProcessedMessageRegistry()
    message_ids = [f"ID-{index}" for index in range(CONCURRENT_DELIVERIES)]

    # Act
    results = await asyncio.gather(
        *(registry.mark_if_new(message_id) for message_id in message_ids)
    )

    # Assert
    assert all(results)
    assert len(registry) == CONCURRENT_DELIVERIES
