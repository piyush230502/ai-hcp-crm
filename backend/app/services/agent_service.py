import logging

from sqlalchemy.orm import Session

from app.agents.graph import AgentConfigurationError, run_interaction_agent
from app.schemas.agent import AgentChatRequest, AgentChatResponse

logger = logging.getLogger(__name__)


async def chat_with_agent(db: Session, request: AgentChatRequest) -> AgentChatResponse:
    """Run one conversational turn asynchronously through the LangGraph agent."""
    try:
        logger.debug(
            "Dispatching agent chat request (model_variant=%s, active_interaction_id=%s)",
            request.model_variant,
            request.active_interaction_id,
        )
        return await run_interaction_agent(db, request)
    except AgentConfigurationError:
        logger.error("Agent service failed due to missing configuration.")
        raise
    except Exception:
        logger.exception("Agent service failed while processing chat request.")
        raise
