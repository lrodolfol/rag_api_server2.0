"""API dependency providers.

Build and cache the infrastructure clients and application services the routes
depend on, wiring them from the typed application configuration. Clients and
services are cached so they are constructed once per process instead of on every
request, and configuration is read lazily (on first use) rather than at import.

It also provides :func:`require_api_key`, the inbound ``x-api-key`` check used
by the routes that only ``rag-auth`` may call.
"""

import hmac
from functools import lru_cache

from fastapi import Depends, Request
from redis.asyncio import Redis

from app.application.analytics import AnalyticsService
from app.application.cache import SemanticCacheService
from app.application.categories import CategoryService
from app.application.deletion import DeletionService
from app.application.registration import RegistrationService
from app.application.search import SearchService
from app.application.whatsapp import WhatsAppMessageService
from app.domain import AuthenticationError
from app.infrastructure.config import AppConfig, AuthConfig, get_config
from app.infrastructure.evolution import EvolutionApiClient
from app.infrastructure.logging.logger import get_logger
from app.infrastructure.message_dedup import InMemoryProcessedMessageRegistry
from app.infrastructure.openai import OpenAIService, create_openai_client
from app.infrastructure.pinecone import (
    PineconeVectorRepository,
    create_pinecone_client,
)
from app.infrastructure.postgres import (
    PostgresAnalyticsRepository,
    PostgresSemanticCacheRepository,
)
from app.infrastructure.rate_limit import InMemoryRateLimiter
from app.infrastructure.redis import (
    RedisAnswerCacheRepository,
    RedisCategoryRepository,
    RedisHistoryRepository,
    create_redis_client,
)
from app.infrastructure.storage import ClientStorageRepository, create_s3_client

logger = get_logger(__name__)


@lru_cache
def _openai_service() -> OpenAIService:
    config: AppConfig = get_config()
    client = create_openai_client(config.open_ai)
    return OpenAIService(client=client, config=config.open_ai)


@lru_cache
def _vector_repository() -> PineconeVectorRepository:
    config: AppConfig = get_config()
    client = create_pinecone_client(config.pinecone)
    return PineconeVectorRepository(client=client, config=config.pinecone)


@lru_cache
def _storage_repository() -> ClientStorageRepository:
    config: AppConfig = get_config()
    client = create_s3_client(config.bucket)
    return ClientStorageRepository(client=client, config=config.bucket)


@lru_cache
def _redis_client() -> Redis:
    # Shared by every Redis repository: one connection pool.
    config: AppConfig = get_config()
    return create_redis_client(config.redis)


@lru_cache
def _history_repository() -> RedisHistoryRepository:
    return RedisHistoryRepository(client=_redis_client())


@lru_cache
def _answer_cache_repository() -> RedisAnswerCacheRepository:
    return RedisAnswerCacheRepository(client=_redis_client())


@lru_cache
def _category_repository() -> RedisCategoryRepository:
    return RedisCategoryRepository(
        client=_redis_client(), config=get_config().categories
    )


@lru_cache
def _category_service() -> CategoryService:
    return CategoryService(
        repository=_category_repository(), config=get_config().categories
    )


@lru_cache
def _semantic_cache_repository() -> PostgresSemanticCacheRepository:
    config: AppConfig = get_config()
    return PostgresSemanticCacheRepository(
        postgres_config=config.postgres,
        semantic_cache_config=config.semantic_cache,
    )


@lru_cache
def _semantic_cache_service() -> SemanticCacheService:
    return SemanticCacheService(repository=_semantic_cache_repository())


@lru_cache
def _analytics_service() -> AnalyticsService:
    config: AppConfig = get_config()
    repository = PostgresAnalyticsRepository(
        postgres_config=config.postgres, analytics_config=config.analytics
    )
    return AnalyticsService(
        repository=repository, user_hash_salt=config.analytics.user_hash_salt
    )


@lru_cache
def _rate_limiter() -> InMemoryRateLimiter:
    # Cached so the in-memory per-IP windows are shared across all requests.
    return InMemoryRateLimiter()


@lru_cache
def _evolution_client() -> EvolutionApiClient:
    return EvolutionApiClient(config=get_config().evolution_api)


@lru_cache
def _processed_message_registry() -> InMemoryProcessedMessageRegistry:
    # Cached so every request shares one registry: deduplication depends on it.
    return InMemoryProcessedMessageRegistry()


def get_registration_service() -> RegistrationService:
    """Provide the registration service wired with its infrastructure deps."""
    return RegistrationService(
        openai_service=_openai_service(),
        vector_repository=_vector_repository(),
        storage_repository=_storage_repository(),
        category_service=_category_service(),
        semantic_cache=_semantic_cache_service(),
        answer_cache=_answer_cache_repository(),
    )


def get_deletion_service() -> DeletionService:
    """Provide the company deletion service wired with its infrastructure deps."""
    return DeletionService(
        vector_repository=_vector_repository(),
        storage_repository=_storage_repository(),
        semantic_cache=_semantic_cache_service(),
        answer_cache=_answer_cache_repository(),
    )


def get_search_service() -> SearchService:
    """Provide the shared RAG search service wired with its infrastructure deps."""
    return SearchService(
        openai_service=_openai_service(),
        vector_repository=_vector_repository(),
        history_repository=_history_repository(),
        answer_cache=_answer_cache_repository(),
        semantic_cache=_semantic_cache_service(),
        fingerprint_config=get_config().finger_print,
        category_service=_category_service(),
        analytics=_analytics_service(),
    )


def get_category_service() -> CategoryService:
    """Provide the knowledge-base categories service backed by the Redis catalog."""
    return _category_service()


def get_rate_limiter() -> InMemoryRateLimiter:
    """Provide the process-wide in-memory per-IP rate limiter."""
    return _rate_limiter()


def get_whatsapp_message_service() -> WhatsAppMessageService:
    """Provide the WhatsApp orchestration service (filter, dedup, RAG and send)."""
    return WhatsAppMessageService(
        search_service=get_search_service(),
        evolution_client=_evolution_client(),
        message_registry=_processed_message_registry(),
    )


def _auth_config() -> AuthConfig:
    return get_config().auth


def get_auth_config() -> AuthConfig:
    """Provide the inbound API-key configuration (key and header name)."""
    return _auth_config()


async def require_api_key(
    request: Request, auth_config: AuthConfig = Depends(get_auth_config)
) -> None:
    """Reject the request unless its API-key header matches ``RAG_API_KEY``.

    The comparison runs in constant time. The rejection log carries only the
    method and path: never the received value, the key or the request body.
    """
    received = request.headers.get(auth_config.header_name, "")
    expected = auth_config.api_key.get_secret_value()
    if received and hmac.compare_digest(received.encode(), expected.encode()):
        return
    logger.warning(
        "Rejected request without a valid API key: %s %s",
        request.method,
        request.url.path,
    )
    raise AuthenticationError("Unauthorized")
