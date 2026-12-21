from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.interaction import (
    InteractionPreviewResponse,
    InteractionResponse,
    SampleDistributedItem,
    SentimentType,
)

ModelVariant = Literal["primary", "optional"]


class ExtractedInteractionFields(BaseModel):
    """Structured extraction matching the 11 interaction form fields plus optional AI summary.

    Every field is nullable so unstated details remain None instead of being fabricated.
    """

    title: str | None = Field(
        default=None,
        max_length=120,
        description="Short 3-6 word factual thread title for this interaction.",
    )
    hcp_name: str | None = Field(default=None, max_length=255)
    interaction_type: str | None = Field(default=None, max_length=50)
    interaction_date: str | None = Field(
        default=None,
        description="ISO date YYYY-MM-DD only if explicitly stated or clearly anchored by the user.",
    )
    interaction_time: str | None = Field(
        default=None,
        description="ISO time HH:MM or HH:MM:SS only if explicitly stated by the user.",
    )
    attendees: list[str] | None = None
    topics_discussed: str | None = None
    materials_shared: list[str] | None = None
    samples_distributed: list[str | SampleDistributedItem] | None = None
    hcp_sentiment: SentimentType | None = None
    outcomes: str | None = None
    follow_up_actions: str | None = None
    ai_summary: str | None = None


class AgentChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1)


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    current_form_state: dict[str, Any] | None = None
    active_interaction_id: int | None = Field(default=None, ge=1)
    history: list[AgentChatMessage] | None = None
    model_variant: ModelVariant = "primary"


class AgentChatResponse(BaseModel):
    reply: str
    extracted_fields: ExtractedInteractionFields
    form_state: dict[str, Any]
    action: Literal[
        "populate_form",
        "log_interaction",
        "edit_interaction",
        "clear_form",
        "preview_form",
        "none",
    ] = "none"
    saved_interaction: InteractionResponse | None = None
    preview_data: InteractionPreviewResponse | None = None
    cleared: bool = False
    tools_used: list[str] = Field(default_factory=list)
    model_used: str
