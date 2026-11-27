from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, field_validator

EventName = Literal[
    "session_started", "registration_started", "registration_completed", "login_completed",
    "news_feed_viewed", "news_card_clicked", "news_detail_viewed", "ai_analysis_viewed",
    "ai_analysis_expanded", "source_link_clicked", "quote_viewed", "search_performed",
    "filter_applied", "chat_started", "chat_message_sent", "chat_response_completed",
    "chat_response_failed", "feedback_submitted", "experiment_exposed", "research_task_started",
    "research_task_completed",
]

SafeProperties = Annotated[dict[str, Any], Field(default_factory=dict, max_length=12)]


class ProductEventIn(BaseModel):
    event_id: Annotated[str, Field(min_length=8, max_length=64)]
    name: EventName
    occurred_at: datetime
    anonymous_id: str | None = Field(default=None, min_length=8, max_length=64)
    session_id: Annotated[str, Field(min_length=8, max_length=64)]
    properties: SafeProperties = Field(default_factory=dict)
    schema_version: int = Field(default=1, ge=1, le=1)
    source: Literal["web", "tauri"] = "web"

    @field_validator("properties")
    @classmethod
    def reject_sensitive_or_large_properties(cls, value: dict[str, Any]) -> dict[str, Any]:
        forbidden = {"password", "token", "authorization", "email", "message", "content", "comment"}
        clean: dict[str, Any] = {}
        for key, item in value.items():
            if key.lower() in forbidden or not key.replace("_", "").isalnum():
                raise ValueError("unsupported analytics property")
            if not isinstance(item, (str, int, float, bool)) or (isinstance(item, str) and len(item) > 120):
                raise ValueError("analytics properties must be short scalar values")
            clean[key] = item
        return clean


class TrackEventOut(BaseModel):
    accepted: bool
    duplicate: bool = False


class AnalyticsOverviewOut(BaseModel):
    period_start: datetime
    period_end: datetime
    active_users: int
    sessions: int
    new_registrations: int
    activated_users: int
    activation_rate: float | None
    ai_analysis_views: int
    ai_success_rate: float | None
    funnel: list[dict[str, int | str | float | None]]
    feedback_responses: int
    feedback_useful_rate: float | None
    factual_error_reports: int
    research_started: int
    research_completed: int
    experiment_variants: list[dict[str, int | float | str | None]]
    note: str


class SampleSizeIn(BaseModel):
    metric_type: Literal["continuous", "binary"]
    alpha: float = Field(default=0.05, gt=0, lt=1)
    power: float = Field(default=0.8, gt=0, lt=1)
    allocation_ratio: float = Field(default=1, gt=0, le=10)
    baseline: float | None = Field(default=None, gt=0, lt=1)
    expected: float | None = Field(default=None, gt=0, lt=1)
    std_dev: float | None = Field(default=None, gt=0)
    absolute_mde: float | None = Field(default=None, gt=0)
    daily_traffic: int | None = Field(default=None, gt=0)


class SampleSizeOut(BaseModel):
    control: int
    treatment: int
    total: int
    estimated_days: int | None
    method: str
    warning: str


class AiFeedbackIn(BaseModel):
    news_slug: str = Field(min_length=1, max_length=512)
    useful: bool
    factual_error: bool = False

    @field_validator("news_slug")
    @classmethod
    def validate_news_slug(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or "/" in normalized or "\\" in normalized or any(char.isspace() for char in normalized):
            raise ValueError("invalid news slug")
        return normalized


class AiFeedbackOut(BaseModel):
    saved: bool


class ResearchStartIn(BaseModel):
    news_slug: str = Field(min_length=1, max_length=512)
    anonymous_id: str | None = Field(default=None, min_length=8, max_length=64)

    @field_validator("news_slug")
    @classmethod
    def validate_news_slug(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or "/" in normalized or "\\" in normalized or any(char.isspace() for char in normalized):
            raise ValueError("invalid news slug")
        return normalized


class ResearchStartOut(BaseModel):
    experiment_id: str
    variant: Literal["control", "treatment"]
    session_id: str


class ResearchCompleteIn(BaseModel):
    # The UI sends an option ID rather than answer text; only correctness is persisted.
    answer_option: Literal["supported_fact", "guaranteed_growth", "investment_recommendation"]
    usefulness_rating: int = Field(ge=1, le=5)
    anonymous_id: str | None = Field(default=None, min_length=8, max_length=64)


class ResearchCompleteOut(BaseModel):
    saved: bool
