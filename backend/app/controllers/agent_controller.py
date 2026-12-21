import logging

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.agents.graph import AgentConfigurationError
from app.schemas.agent import AgentChatRequest, AgentChatResponse
from app.services import agent_service

logger = logging.getLogger(__name__)


async def chat(db: Session, request: AgentChatRequest) -> AgentChatResponse:
    """Handle /agent/chat requests asynchronously and map errors to HTTP status codes."""
    try:
        return await agent_service.chat_with_agent(db, request)
    except AgentConfigurationError as exc:
        logger.error(
            "Returning 503 for /agent/chat (model_variant=%s): %s",
            request.model_variant,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        # Log the exact exception type and traceback so 502 root causes are immediately visible.
        logger.exception(
            "Returning 502 for /agent/chat (model_variant=%s, active_interaction_id=%s, error=%s: %s)",
            request.model_variant,
            request.active_interaction_id,
            type(exc).__name__,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI assistant request failed. Please try again.",
        ) from exc
