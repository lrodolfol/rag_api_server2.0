"""Shared RAG search service.

Orchestrates the single retrieval-augmented-generation pipeline shared by the
WhatsApp and online-chat endpoints, so the flow is defined once:

* reject short messages (fewer than two letters, e.g. ``"..."`` or ``"1234"``)
  without calling the language model: the client receives a single random
  ``_INVALID_MESSAGE_RESPONSES`` hint and nothing else runs (no cache, history,
  embedding, vector search or OpenAI call, and nothing is persisted);
* answer messages made only of greetings or thanks (``"oi"``, ``"bom dia"``,
  ``"obrigado"``) without calling the language model: the client receives a
  single random reply of the :class:`MessageCategory` (never prefixed with an
  ``_ANSWER_MESSAGES`` intro) and nothing else runs (no cache, history,
  embedding, vector search or OpenAI call, and nothing is persisted);
* look up the exact answer cache by the question fingerprint; the stored
  ``{"respostas": [...]}`` JSON is parsed into a :class:`ChatAnswer` (hit
  returns early, without embedding the question or consulting the semantic
  cache; a corrupted value is logged and treated as a miss);
* generate the embedding of the normalized question once (reused downstream);
* look up the semantic cache with that embedding; only matches whose similarity
  reaches ``SIMILARITY_THRESHOLD`` count, and their answers are merged (most
  similar first, without duplicated items); a hit returns the merged answer and
  also stores its JSON in the exact cache under the current key, indexed under
  the categories of the accepted matches;
* load the user's prior history for the channel;
* classify the question alone (no history) into one of the catalog categories
  with the language model; the search runs without a category filter when the
  catalog is empty, the model returns no known category, or the call fails
  (logged as a warning);
* query the vector store with that embedding (only matches above the
  similarity threshold), restricted to the category when one was found;
* ask the language model for a :class:`ChatAnswer` from the guide, history and
  matches;
* store the answer JSON in the exact and semantic caches when it is cacheable;
  both record the slug of the category the question was classified in (``None``
  when the search ran without a category filter): the semantic entry in its
  ``category`` column, the exact entry in that category's index, so a change in
  one of its services invalidates the answer;
* persist the question/answer turn (items joined into readable text),
  refreshing the 30-minute history TTL; when the answer came from the RAG
  pipeline, the assistant message also records the matched texts sent to the
  model in ``context.rag_matches`` (in vector-store order). Answers from the
  exact or semantic cache, or a search without matches, are stored without
  ``context``, and the caches never receive the matches;
* return the messages for the client: a random intro followed by each item, or
  a single random 'not found' message when there are no items;
* record one anonymized usage event per message (when an
  :class:`AnalyticsService` is given) with how it was answered (short, greeting,
  exact cache, semantic cache, RAG pipeline or error), the category slug, the
  number of answer items and the latency. A failed search records ``error`` and
  the exception is re-raised unchanged.

The service is channel-agnostic: callers pass the :class:`HistoryChannel` and the
per-channel user key (WhatsApp number or online ``user_code``), keeping the
pipeline free of any endpoint-specific payload shape. Both answer caches are
shared across channels because they depend only on the question and the
configured versions. Every external interaction is delegated to the existing
infrastructure and cache services, so this layer only coordinates the steps
without duplicating their logic.
"""
import time
from random import choice
from typing import Final, NamedTuple

from app.application.analytics import AnalyticsService
from app.application.cache import (
    SemanticCacheService,
    build_cache_key,
    build_fingerprint,
    is_cacheable_answer,
)
from app.application.categories import CategoryService
from app.application.text_processing import (
    MessageCategory,
    MessageClassifierService,
    is_short_message,
)
from app.domain import (
    CacheFingerprint,
    ChatAnswer,
    InvalidChatAnswerError,
    MessageContext,
    MessageHistoryItem,
    MessageRole,
    OpenIaException,
    PayloadQuestionOpenIA,
    SearchOutcome,
    SemanticCacheMatch,
)
from app.infrastructure.config import FingerPrintConfig
from app.infrastructure.logging.logger import get_logger
from app.infrastructure.openai import OpenAIService
from app.infrastructure.pinecone import PineconeVectorRepository, VectorMatch
from app.infrastructure.redis import (
    HistoryChannel,
    RedisAnswerCacheRepository,
    RedisHistoryRepository,
)

logger = get_logger(__name__)

_LOGGED_KEY_LENGTH: Final[int] = 8
_NOT_FOUND_MESSAGES: Final[tuple[str, ...]] = (
    "Não encontrei resultados para sua busca. Que tal tentar de outra forma?",
    "Poxa, não encontrei opções relacionadas à sua pesquisa.",
    "Não localizei estabelecimentos que correspondam à sua busca.",
    "Ops, não encontrei nenhuma referência, mas podemos tentar outro tema!",
    "hmm :( não encontrei respostas. Que tal tentar com outras palavras?",
    "Talvez utilizando outros termos eu consiga encontrar o que procura.",
    "Dessa vez você não teve sorte na busca. Vamos tentar com outra busca?",
    "Não encontrei o que você procura desta vez. Vamos tentar novamente?",
)
_ANSWER_MESSAGES: Final[tuple[str, ...]] = (
    "Encontrei algumas opções que podem atender à sua necessidade!",
    "Boa notícia! Encontrei alguns estabelecimentos para você.",
    "Separei algumas opções que podem ser interessantes para você.",
    "Encontrei alguns resultados relacionados à sua busca. Confira!",
    "Tenho algumas sugestões que podem ajudar você!",
    "Olha só o que encontrei para você!",
    "Encontrei algumas opções interessantes. Vamos conferir?",
    "Achei algumas alternativas que podem ser exatamente o que você procura!",
    "Tenho algumas sugestões para facilitar sua busca.",
    "Dá uma olhada nessas opções que encontrei!",
    "Encontrei opções que podem atender você!",
    "Localizei certas respostas relacionadas à sua busca.",
    "Encontrei boas opções próximas ao que você procura.",
    "Separei alguns serviços que podem ser úteis para você.",
    "Encontrei uma opção que pode atender à sua necessidade!",
    "Localizei resultados relevantes para sua busca.",
    "Essas opções podem ajudar você.",
)
_INVALID_MESSAGE_RESPONSES: Final[tuple[str, ...]] = (
    "Opa! Não consegui entender sua mensagem. Pode tentar novamente?",
    "Hmm... Acho que sua mensagem ficou um pouquinho curta. Pode me contar mais?",
    "Estou aqui para ajudar! Que tal escrever um pouco mais sobre o que procura?",
    "Ops! Não consegui identificar sua dúvida. Pode explicar melhor?",
    "Vamos tentar novamente? Me conte um pouquinho mais sobre o que você precisa!",
    "Sua mensagem parece estar incompleta. Pode enviar novamente?",
    "Quero muito ajudar! Mas preciso de um pouco mais de informação.",
    "Não consegui entender muito bem. Poderia reformular sua mensagem?",
    "Pode me dar mais detalhes? Assim consigo encontrar informações melhores para você!",
    "Acho que faltou alguma informação. Que tal tentar novamente?",
    "Estou pronto para ajudar! Só preciso entender melhor o que você procura.",
    "Eita! Não consegui compreender sua mensagem. Pode escrever de outra forma?",
    "Vamos lá! Me conte um pouco mais para que eu possa ajudar você.",
    "Sua mensagem ficou um pouco vaga. Pode explicar melhor o que deseja saber?",
    "Não consegui identificar o que você precisa. Tente enviar uma pergunta mais completa!",
)


class _PipelineResult(NamedTuple):
    """Answer of the RAG pipeline, the category slug and the matched texts used."""

    answer: ChatAnswer
    category_slug: str | None
    rag_matches: list[str]


class _ResolvedAnswer(NamedTuple):
    """Answer for the client, the RAG matched texts behind it and where it came from.

    ``rag_matches`` is empty when the answer came from a cache; ``category_slug``
    is only known when the RAG pipeline ran.
    """

    answer: ChatAnswer
    rag_matches: list[str]
    outcome: SearchOutcome
    category_slug: str | None = None


class _SearchResult(NamedTuple):
    """Messages for the client plus the analytics data of how they were produced."""

    messages: list[str]
    outcome: SearchOutcome
    category_slug: str | None = None
    results_count: int = 0


class _AcceptedAnswer(NamedTuple):
    """Parsed answer of a semantic match at or above the threshold, with its category."""

    answer: ChatAnswer
    category_slug: str | None


class SearchService:
    """Coordinate the shared RAG search pipeline for both channels."""

    SIMILARITY_THRESHOLD: Final[float] = 0.81

    def __init__(
        self,
        openai_service: OpenAIService,
        vector_repository: PineconeVectorRepository,
        history_repository: RedisHistoryRepository,
        answer_cache: RedisAnswerCacheRepository,
        semantic_cache: SemanticCacheService,
        fingerprint_config: FingerPrintConfig,
        category_service: CategoryService,
        message_classifier: MessageClassifierService | None = None,
        analytics: AnalyticsService | None = None,
    ) -> None:
        self._openai = openai_service
        self._vectors = vector_repository
        self._history = history_repository
        self._answer_cache = answer_cache
        self._semantic_cache = semantic_cache
        self._fingerprint_config = fingerprint_config
        self._categories = category_service
        self._message_classifier = message_classifier or MessageClassifierService()
        self._analytics = analytics

    async def search(
        self, channel: HistoryChannel, user_key: str, question: str
    ) -> list[str]:
        """Return the client messages and record the usage event of the message."""
        started_at = time.perf_counter()
        try:
            result = await self._resolve(channel, user_key, question)
        except Exception:
            failed = _SearchResult([], SearchOutcome.ERROR)
            await self._record(channel, user_key, started_at, failed)
            raise
        await self._record(channel, user_key, started_at, result)
        return result.messages

    async def _resolve(
        self, channel: HistoryChannel, user_key: str, question: str
    ) -> _SearchResult:
        """Answer from a short/greeting reply, a cached answer or the full RAG pipeline."""
        if is_short_message(question):
            return _SearchResult(self._short_message_reply(channel), SearchOutcome.SHORT)

        greeting_category = self._message_classifier.classify(question)
        if greeting_category is not None:
            return _SearchResult(
                self._greeting_reply(channel, greeting_category), SearchOutcome.GREETING
            )

        logger.info("Starting RAG pipeline for channel='%s'", channel.value)

        fingerprint = build_fingerprint(question, self._fingerprint_config)
        cache_key = build_cache_key(fingerprint)
        cached_answer = await self._get_cached_answer(channel, cache_key)

        if cached_answer is not None:
            resolved = _ResolvedAnswer(cached_answer, [], SearchOutcome.EXACT_CACHE)
        else:
            resolved = await self._answer_on_cache_miss(
                channel, user_key, question, fingerprint, cache_key
            )
        await self._persist_turn(
            channel, user_key, question, resolved.answer, resolved.rag_matches
        )
        return _SearchResult(
            self._to_client_messages(resolved.answer),
            resolved.outcome,
            resolved.category_slug,
            len(resolved.answer.respostas),
        )

    async def _record(
        self,
        channel: HistoryChannel,
        user_key: str,
        started_at: float,
        result: _SearchResult,
    ) -> None:
        """Record the usage event of the message when analytics are enabled."""
        if self._analytics is None:
            return
        await self._analytics.record(
            channel,
            user_key,
            result.outcome,
            started_at=started_at,
            results_count=result.results_count,
            category=result.category_slug,
        )

    @staticmethod
    def _short_message_reply(channel: HistoryChannel) -> list[str]:
        """Answer a content-less message with a random hint, skipping the whole pipeline."""
        logger.info("Short message received for channel='%s', skipping RAG pipeline", channel.value)
        return [choice(_INVALID_MESSAGE_RESPONSES)]

    def _greeting_reply(self, channel: HistoryChannel, category: MessageCategory) -> list[str]:
        """Answer a greeting/thanks-only message with a category reply, skipping the pipeline."""
        logger.info(
            "Greeting received for channel='%s' (category='%s'), skipping RAG pipeline",
            channel.value,
            category.value,
        )
        return [self._message_classifier.reply_for(category)]

    @staticmethod
    def _to_client_messages(answer: ChatAnswer) -> list[str]:
        """Prefix the items with a random intro, or return a random 'not found' message."""
        if answer.is_empty():
            return [choice(_NOT_FOUND_MESSAGES)]
        return [choice(_ANSWER_MESSAGES), *answer.respostas]

    async def _get_cached_answer(
        self, channel: HistoryChannel, cache_key: str
    ) -> ChatAnswer | None:
        """Return the exact-match cached answer, logging the hit or miss."""
        raw_answer = await self._answer_cache.get(cache_key)
        cached_answer = None if raw_answer is None else self._parse_cached(raw_answer, "exact")
        outcome = "hit, skipping RAG pipeline" if cached_answer is not None else "miss"
        logger.info(
            "Cache %s for channel='%s' (key='%s')",
            outcome,
            channel.value,
            cache_key[:_LOGGED_KEY_LENGTH],
        )
        return cached_answer

    @staticmethod
    def _parse_cached(raw_answer: str, cache_name: str) -> ChatAnswer | None:
        """Parse a cached answer JSON; a corrupted value is logged and ignored (miss)."""
        try:
            return ChatAnswer.from_json(raw_answer)
        except InvalidChatAnswerError:
            logger.warning("Ignoring invalid answer JSON stored in the %s cache", cache_name)
            return None

    async def _answer_on_cache_miss(
        self,
        channel: HistoryChannel,
        user_key: str,
        question: str,
        fingerprint: CacheFingerprint,
        cache_key: str,
    ) -> _ResolvedAnswer:
        """Answer from the semantic cache or, on a miss, from the RAG pipeline."""
        # Embedded once from the normalized text and reused by every later step.
        embedding = await self._openai.generate_embedding_for_question(
            fingerprint.normalized_text
        )
        semantic_answer = await self._answer_from_semantic_cache(
            channel, cache_key, fingerprint, embedding
        )
        if semantic_answer is not None:
            return _ResolvedAnswer(semantic_answer, [], SearchOutcome.SEMANTIC_CACHE)
        result = await self._run_pipeline(channel, user_key, question, embedding)
        await self._store_answer(
            cache_key, fingerprint, question, result.answer, embedding, result.category_slug
        )
        logger.info("RAG pipeline completed, response ready for channel='%s'", channel.value)
        return _ResolvedAnswer(
            result.answer, result.rag_matches, SearchOutcome.RAG, result.category_slug
        )

    async def _answer_from_semantic_cache(
        self,
        channel: HistoryChannel,
        cache_key: str,
        fingerprint: CacheFingerprint,
        embedding: list[float],
    ) -> ChatAnswer | None:
        """Return the merged answer of the matches above the threshold, also caching it.

        The exact-cache entry is indexed under the categories of the accepted
        matches, so it is invalidated together with any of them.
        """
        matches = await self._semantic_cache.find_answer(fingerprint, embedding)
        accepted = self._accepted_answers(matches)
        semantic_answer = self._merge(accepted)
        short_key = cache_key[:_LOGGED_KEY_LENGTH]
        if semantic_answer is None:
            logger.info(
                "Semantic cache miss for channel='%s' (key='%s')", channel.value, short_key
            )
            return None
        logger.info(
            "Semantic cache hit for channel='%s' (key='%s'), skipping RAG pipeline",
            channel.value,
            short_key,
        )
        category_slugs = {item.category_slug for item in accepted}
        await self._answer_cache.set(cache_key, semantic_answer.to_json(), category_slugs)
        return semantic_answer

    @classmethod
    def threshold_evaluate(cls, matches: list[SemanticCacheMatch]) -> ChatAnswer | None:
        """Merge the answers at or above the threshold, or ``None`` if no item is accepted."""
        return cls._merge(cls._accepted_answers(matches))

    @classmethod
    def _accepted_answers(cls, matches: list[SemanticCacheMatch]) -> list[_AcceptedAnswer]:
        """Parse the matches at or above the threshold, skipping corrupted answers."""
        accepted: list[_AcceptedAnswer] = []
        for match in matches:
            if match.similarity < cls.SIMILARITY_THRESHOLD:
                continue
            answer = cls._parse_cached(match.response, "semantic")
            if answer is not None:
                accepted.append(_AcceptedAnswer(answer, match.category))
        return accepted

    @staticmethod
    def _merge(accepted: list[_AcceptedAnswer]) -> ChatAnswer | None:
        """Merge the accepted answers, or ``None`` when the result has no item."""
        merged = ChatAnswer.merge([item.answer for item in accepted])
        return None if merged.is_empty() else merged

    async def _run_pipeline(
        self,
        channel: HistoryChannel,
        user_key: str,
        question: str,
        embedding: list[float],
    ) -> _PipelineResult:
        """Generate the answer from history, vector matches and the language model."""
        history = await self._history.get_history(channel, user_key)
        logger.info("History loaded: %d messages for channel='%s'", len(history), channel.value)
        category_slug = await self._classify_question(question)
        matches = await self._find_matches(embedding, category_slug)
        logger.info("Vector search completed: %d relevant matches found", len(matches))
        payload = PayloadQuestionOpenIA(question=question, chat_historic=history)
        phrases = self._to_phrases(matches)
        logger.info("Requesting chat answer from OpenAI")
        answer = await self._openai.generate_chat_answer(payload, phrases)
        return _PipelineResult(answer, category_slug, phrases)

    async def _store_answer(
        self,
        cache_key: str,
        fingerprint: CacheFingerprint,
        question: str,
        answer: ChatAnswer,
        embedding: list[float],
        category_slug: str | None,
    ) -> None:
        """Store the LLM answer JSON in both caches unless it is not cacheable."""
        if not is_cacheable_answer(answer):
            logger.info("Answer not cacheable (key='%s')", cache_key[:_LOGGED_KEY_LENGTH])
            return
        # The repositories log the successful writes (or their failures).
        await self._answer_cache.set(cache_key, answer.to_json(), {category_slug})
        await self._semantic_cache.store(
            fingerprint, question, answer, embedding, category_slug=category_slug
        )

    async def _classify_question(self, question: str) -> str | None:
        """Return the catalog category slug of ``question``, or ``None`` (no filter)."""
        categories = await self._categories.list_names()
        if not categories:
            logger.info("No categories in the catalog, searching without category filter")
            return None
        try:
            category_name = await self._openai.classify_question(question, categories)
        except OpenIaException:
            logger.warning("Question classification failed, searching without category filter")
            return None
        category = await self._categories.find(category_name)
        if category is None:
            logger.info("No catalog category for the question, searching without category filter")
            return None
        logger.info("Searching in category '%s'", category.slug)
        return category.slug

    async def _find_matches(
        self, embedding: list[float], category_slug: str | None
    ) -> list[VectorMatch]:
        """Return the vector-store matches above the threshold, optionally by category."""
        return await self._vectors.query(embedding, category_slug=category_slug)

    async def _persist_turn(
        self,
        channel: HistoryChannel,
        user_key: str,
        question: str,
        answer: ChatAnswer,
        rag_matches: list[str],
    ) -> None:
        """Append the question and (when it has items) the answer to the history."""
        await self._history.append_message(
            channel, user_key, MessageHistoryItem(role=MessageRole.USER, text=question)
        )
        if not answer.is_empty():
            await self._history.append_message(
                channel, user_key, self._assistant_message(answer, rag_matches)
            )

    @staticmethod
    def _assistant_message(answer: ChatAnswer, rag_matches: list[str]) -> MessageHistoryItem:
        """Build the assistant message, with the RAG context only when there are matches."""
        context = MessageContext(rag_matches=rag_matches) if rag_matches else None
        return MessageHistoryItem(
            role=MessageRole.ASSISTANT, text=answer.as_text(), context=context
        )

    @staticmethod
    def _to_phrases(matches: list[VectorMatch]) -> list[str]:
        """Extract the matched texts passed to the model as context snippets."""
        return [match.text for match in matches]
