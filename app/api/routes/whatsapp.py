"""WhatsApp webhook route.

Thin HTTP handler for the EvolutionAPI ``messages.upsert`` webhook. It asks
:class:`WhatsAppMessageService` whether the message must be answered (ignored
and duplicated webhooks are filtered there) and, when it must, schedules the
RAG search and the replies in background. The webhook is always acknowledged
immediately with the standard :class:`ApiResponse` envelope, so the EvolutionAPI
never retries it because of a timeout. The answer itself is delivered through
the EvolutionAPI, never in this response.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.api.dependencies import get_whatsapp_message_service
from app.api.patterns.response import ApiResponse
from app.application.whatsapp import WhatsAppMessageService
from app.domain import WhatsAppSearchPayload
from app.infrastructure.logging.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(tags=["search"])


@router.post(
    "/whatsapp",
    response_model=ApiResponse,
    status_code=status.HTTP_200_OK,
)
async def search_whatsapp(
    payload: WhatsAppSearchPayload,
    background_tasks: BackgroundTasks,
    service: WhatsAppMessageService = Depends(get_whatsapp_message_service),
) -> ApiResponse:
    """Acknowledge an EvolutionAPI webhook and answer it in background."""

    logger.info("WhatsApp webhook payload received: %s", payload.model_dump_json())
    if await service.accept(payload):
        background_tasks.add_task(service.process, payload)
    else:
        print("failed to accept payload")
    return ApiResponse(
        status_code=status.HTTP_200_OK,
        message="Webhook received",
    )
