"""Unit tests for :class:`InMemoryProcessedMessageRegistry` (TTL and cleanup)."""

import pytest

from app.infrastructure.message_dedup import (
    PROCESSED_MESSAGE_TTL_SECONDS,
    InMemoryProcessedMessageRegistry,
)

MESSAGE_ID = "AC3839886AD6C436B434B2FEDA6C70F5"
OTHER_MESSAGE_ID = "BD4940997BE7D547C545C3GEEB7D81G6"


class _FakeClock:
    """Controllable monotonic clock for deterministic expiry tests."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _registry(clock: _FakeClock) -> InMemoryProcessedMessageRegistry:
    return InMemoryProcessedMessageRegistry(time_source=clock)


def test_should_default_ttl_to_five_minutes() -> None:
    # Assert
    assert PROCESSED_MESSAGE_TTL_SECONDS == 300


@pytest.mark.asyncio
async def test_should_return_true_on_first_mark() -> None:
    # Arrange
    registry = _registry(_FakeClock())

    # Act
    result = await registry.mark_if_new(MESSAGE_ID)

    # Assert
    assert result is True


@pytest.mark.asyncio
async def test_should_return_false_when_id_repeats_within_ttl() -> None:
    # Arrange
    clock = _FakeClock()
    registry = _registry(clock)
    await registry.mark_if_new(MESSAGE_ID)
    clock.advance(PROCESSED_MESSAGE_TTL_SECONDS - 1)

    # Act
    result = await registry.mark_if_new(MESSAGE_ID)

    # Assert
    assert result is False


@pytest.mark.asyncio
async def test_should_return_true_again_after_ttl_expires() -> None:
    # Arrange
    clock = _FakeClock()
    registry = _registry(clock)
    await registry.mark_if_new(MESSAGE_ID)
    clock.advance(PROCESSED_MESSAGE_TTL_SECONDS)

    # Act
    result = await registry.mark_if_new(MESSAGE_ID)

    # Assert
    assert result is True


@pytest.mark.asyncio
async def test_should_track_different_ids_independently() -> None:
    # Arrange
    registry = _registry(_FakeClock())
    await registry.mark_if_new(MESSAGE_ID)

    # Act
    other_result = await registry.mark_if_new(OTHER_MESSAGE_ID)
    repeated_result = await registry.mark_if_new(MESSAGE_ID)

    # Assert
    assert other_result is True
    assert repeated_result is False


@pytest.mark.asyncio
async def test_should_purge_expired_ids_from_memory() -> None:
    # Arrange
    clock = _FakeClock()
    registry = _registry(clock)
    await registry.mark_if_new(MESSAGE_ID)
    await registry.mark_if_new(OTHER_MESSAGE_ID)
    clock.advance(PROCESSED_MESSAGE_TTL_SECONDS)

    # Act
    await registry.mark_if_new("NEW_MESSAGE_ID")

    # Assert
    assert len(registry) == 1


@pytest.mark.asyncio
async def test_should_keep_ids_that_are_still_within_ttl() -> None:
    # Arrange
    clock = _FakeClock()
    registry = _registry(clock)
    await registry.mark_if_new(MESSAGE_ID)
    clock.advance(PROCESSED_MESSAGE_TTL_SECONDS - 1)

    # Act
    await registry.mark_if_new(OTHER_MESSAGE_ID)

    # Assert
    assert len(registry) == 2
