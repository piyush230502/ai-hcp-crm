from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.controllers import agent_controller
from app.core.security import require_admin_session
from app.db.session import get_db
from app.schemas.agent import AgentChatRequest, AgentChatResponse

router = APIRouter(
    prefix="/agent",
    tags=["agent"],
    dependencies=[Depends(require_admin_session)],
)


@router.post(
    "/chat",
    response_model=AgentChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a natural-language prompt to the LangGraph HCP interaction agent",
)
async def chat(
    payload: AgentChatRequest,
    db: Session = Depends(get_db),
) -> AgentChatResponse:
    """Delegate conversational agent turns asynchronously to the agent controller."""
    return await agent_controller.chat(db, payload)
