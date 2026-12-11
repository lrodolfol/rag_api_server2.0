"""Unit tests for the usage events recorded by :class:`SearchService`."""

from unittest.mock import AsyncMock

import pytest

from app.application.categories import CategoryService
from app.application.search import SearchService
from app.domain import ChatAnswer, OpenIaException, SearchOutcome, SemanticCacheMatch
from app.infrastructure.config import CategoriesConfig, FingerPrintConfig
from app.infrastructure.pinecone import VectorMatch
from app.infrastructure.redis import HistoryChannel

FINGER_PRINT = FingerPrintConfig(
    prompt_version="1.0.0", rules_version="1.0.0", model_capability="economic"
)
CATALOG = ["ALIMENTAÇÃO", "BELEZA"]
CATEGORIES_CONFIG = CategoriesConfig(
    redis_key="knowledge_categories", initial=CATALOG, fallback="OUTROS"
)
PHONE = "5535999999999"
QUESTION = "onde comer pizza?"


class _Doubles:
    """Search service under test with mocked collaborators and analytics."""

    def __init__(self, *, with_analytics: bool = True) -> None:
        self.openai = AsyncMock()
        self.openai.generate_embedding_for_question.return_value = [0.1, 0.2]
        self.openai.generate_chat_answer.return_value = ChatAnswer(
            respostas=["Pizzaria A", "Pizzaria B"]
        )
        self.openai.classify_question.return_value = "ALIMENTAÇÃO"
        self.vectors = AsyncMock()
        self.vectors.query.return_value = [
            VectorMatch(id="id", score=0.9, text="Pizzaria A", user_code="123")
        ]
        self.history = AsyncMock()
        self.history.get_history.return_value = []
        self.answer_cache = AsyncMock()
        self.answer_cache.get.return_value = None
        self.semantic_cache = AsyncMock()
        self.semantic_cache.find_answer.return_value = []
        category_repository = AsyncMock()
        category_repository.get_all.return_value = list(CATALOG)
        self.analytics = AsyncMock()
        self.service = SearchService(
            openai_service=self.openai,
            vector_repository=self.vectors,
            history_repository=self.history,
            answer_cache=self.answer_cache,
            semantic_cache=self.semantic_cache,
            fingerprint_config=FINGER_PRINT,
            category_service=CategoryService(category_repository, CATEGORIES_CONFIG),
            analytics=self.analytics if with_analytics else None,
        )

    def recorded(self) -> tuple[tuple, dict]:
        self.analytics.record.assert_awaited_once()
        call = self.analytics.record.await_args
        return call.args, call.kwargs


@pytest.mark.asyncio
async def test_should_record_rag_outcome_with_category_and_results() -> None:
    # Arrange
    doubles = _Doubles()

    # Act
    await doubles.service.search(HistoryChannel.WHATSAPP, PHONE, QUESTION)

    # Assert
    args, kwargs = doubles.recorded()
    assert args == (HistoryChannel.WHATSAPP, PHONE, SearchOutcome.RAG)
    assert kwargs["category"] == "alimentacao"
    assert kwargs["results_count"] == 2
    assert isinstance(kwargs["started_at"], float)


@pytest.mark.asyncio
async def test_should_record_zero_results_when_nothing_is_found() -> None:
    # Arrange
    doubles = _Doubles()
    doubles.openai.generate_chat_answer.return_value = ChatAnswer(respostas=[])

    # Act
    await doubles.service.search(HistoryChannel.ONLINE, "ABC123", QUESTION)

    # Assert
    args, kwargs = doubles.recorded()
    assert args[2] == SearchOutcome.RAG
    assert kwargs["results_count"] == 0


@pytest.mark.asyncio
async def test_should_record_exact_cache_outcome() -> None:
    # Arrange
    doubles = _Doubles()
    doubles.answer_cache.get.return_value = ChatAnswer(respostas=["Pizzaria A"]).to_json()

    # Act
    await doubles.service.search(HistoryChannel.ONLINE, "ABC123", QUESTION)

    # Assert
    args, kwargs = doubles.recorded()
    assert args[2] == SearchOutcome.EXACT_CACHE
    assert kwargs["results_count"] == 1
    assert kwargs["category"] is None


@pytest.mark.asyncio
async def test_should_record_semantic_cache_outcome() -> None:
    # Arrange
    doubles = _Doubles()
    doubles.semantic_cache.find_answer.return_value = [
        SemanticCacheMatch(
            input_text="pizza",
            response=ChatAnswer(respostas=["Pizzaria A"]).to_json(),
            distance=0.05,
            similarity=0.95,
            category="alimentacao",
        )
    ]

    # Act
    await doubles.service.search(HistoryChannel.WHATSAPP, PHONE, QUESTION)

    # Assert
    args, kwargs = doubles.recorded()
    assert args[2] == SearchOutcome.SEMANTIC_CACHE
    assert kwargs["results_count"] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("message", "outcome"),
    [("...", SearchOutcome.SHORT), ("bom dia", SearchOutcome.GREETING)],
)
async def test_should_record_short_and_greeting_outcomes_without_pipeline(
    message: str, outcome: SearchOutcome
) -> None:
    # Arrange
    doubles = _Doubles()

    # Act
    await doubles.service.search(HistoryChannel.WHATSAPP, PHONE, message)

    # Assert
    args, kwargs = doubles.recorded()
    assert args[2] == outcome
    assert kwargs["results_count"] == 0
    doubles.openai.generate_embedding_for_question.assert_not_awaited()


@pytest.mark.asyncio
async def test_should_record_error_and_reraise_when_search_fails() -> None:
    # Arrange
    doubles = _Doubles()
    doubles.openai.generate_chat_answer.side_effect = OpenIaException("boom")

    # Act
    with pytest.raises(OpenIaException):
        await doubles.service.search(HistoryChannel.ONLINE, "ABC123", QUESTION)

    # Assert
    args, kwargs = doubles.recorded()
    assert args[2] == SearchOutcome.ERROR
    assert kwargs["results_count"] == 0


@pytest.mark.asyncio
async def test_should_answer_normally_without_analytics() -> None:
    # Arrange
    doubles = _Doubles(with_analytics=False)

    # Act
    messages = await doubles.service.search(HistoryChannel.WHATSAPP, PHONE, QUESTION)

    # Assert
    assert messages[1:] == ["Pizzaria A", "Pizzaria B"]
    doubles.analytics.record.assert_not_awaited()
