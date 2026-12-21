from datetime import date, datetime, time
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    Enum as SQLEnum,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

SENTIMENT_VALUES = ("Positive", "Neutral", "Negative")


class Interaction(Base):
    """Approved SQLAlchemy ORM model for HCP interactions."""

    __tablename__ = "interactions"
    __table_args__ = (
        Index("idx_interactions_hcp_date", "hcp_name", "interaction_date"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[int] = mapped_column(
        # Unsigned BIGINT on MySQL; falls back to INTEGER for SQLite unit tests.
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    hcp_name: Mapped[str] = mapped_column(String(255), nullable=False)
    interaction_type: Mapped[str] = mapped_column(String(50), nullable=False)
    interaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    interaction_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    attendees: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    topics_discussed: Mapped[str | None] = mapped_column(Text, nullable=True)
    materials_shared: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    samples_distributed: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    hcp_sentiment: Mapped[str | None] = mapped_column(
        SQLEnum(
            *SENTIMENT_VALUES,
            name="hcp_sentiment_enum",
            native_enum=True,
            create_constraint=True,
        ),
        nullable=True,
    )
    outcomes: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_actions: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
