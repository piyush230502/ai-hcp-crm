from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SentimentType = Literal["Positive", "Neutral", "Negative"]

FORM_FIELD_NAMES = (
    "hcp_name",
    "interaction_type",
    "interaction_date",
    "interaction_time",
    "attendees",
    "topics_discussed",
    "materials_shared",
    "samples_distributed",
    "hcp_sentiment",
    "outcomes",
    "follow_up_actions",
    "ai_summary",
)


def _strip_required_text(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_label} cannot be blank.")
    return cleaned


class SampleDistributedItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    quantity: int | None = Field(default=None, ge=1)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_required_text(value, "Sample name")


class InteractionBase(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    hcp_name: str = Field(..., min_length=1, max_length=255)
    interaction_type: str = Field(..., min_length=1, max_length=50)
    interaction_date: date
    interaction_time: time | None = None
    attendees: list[str] | None = None
    topics_discussed: str | None = None
    materials_shared: list[str] | None = None
    samples_distributed: list[str | SampleDistributedItem] | None = None
    hcp_sentiment: SentimentType | None = None
    outcomes: str | None = None
    follow_up_actions: str | None = None
    ai_summary: str | None = None

    @field_validator("hcp_name")
    @classmethod
    def validate_hcp_name(cls, value: str) -> str:
        return _strip_required_text(value, "hcp_name")

    @field_validator("interaction_type")
    @classmethod
    def validate_interaction_type(cls, value: str) -> str:
        return _strip_required_text(value, "interaction_type")


class InteractionCreate(InteractionBase):
    pass


class InteractionUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    hcp_name: str | None = Field(default=None, min_length=1, max_length=255)
    interaction_type: str | None = Field(default=None, min_length=1, max_length=50)
    interaction_date: date | None = None
    interaction_time: time | None = None
    attendees: list[str] | None = None
    topics_discussed: str | None = None
    materials_shared: list[str] | None = None
    samples_distributed: list[str | SampleDistributedItem] | None = None
    hcp_sentiment: SentimentType | None = None
    outcomes: str | None = None
    follow_up_actions: str | None = None
    ai_summary: str | None = None

    @field_validator("hcp_name", "interaction_type")
    @classmethod
    def validate_required_strings_not_null_or_blank(
        cls, value: str | None, info
    ) -> str:
        if value is None:
            raise ValueError(f"{info.field_name} cannot be null.")
        return _strip_required_text(value, info.field_name)

    @field_validator("interaction_date")
    @classmethod
    def validate_required_date_not_null(cls, value: date | None) -> date:
        if value is None:
            raise ValueError("interaction_date cannot be null.")
        return value


class InteractionResponse(InteractionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class InteractionPreviewRequest(BaseModel):
    id: int | None = None
    hcp_name: str | None = Field(default=None, max_length=255)
    interaction_type: str | None = Field(default=None, max_length=50)
    interaction_date: date | None = None
    interaction_time: time | None = None
    attendees: list[str] | None = None
    topics_discussed: str | None = None
    materials_shared: list[str] | None = None
    samples_distributed: list[str | SampleDistributedItem] | None = None
    hcp_sentiment: SentimentType | None = None
    outcomes: str | None = None
    follow_up_actions: str | None = None
    ai_summary: str | None = None


class InteractionPreviewResponse(BaseModel):
    document_title: str = "HCP Interaction Record"
    is_saved: bool
    id: int | None = None
    generated_at: datetime
    fields: dict[str, object]


class ClearFormResponse(BaseModel):
    cleared: bool = True
    message: str = "Unsaved interaction form state cleared. Saved records were not modified."
    form_state: dict[str, None]
