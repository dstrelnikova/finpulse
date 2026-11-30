from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

EventName = Literal[
    "registration_started", "registration_completed", "login_completed",
    "news_feed_viewed", "news_card_clicked", "news_detail_viewed", "ai_analysis_viewed",
    "ai_analysis_expanded", "source_link_clicked", "quote_viewed", "search_performed",
    "filter_applied", "chat_started", "chat_message_sent", "chat_response_completed",
    "chat_response_failed", "feedback_submitted", "experiment_exposed", "research_task_started",
    "research_task_completed",
]

SafeProperties = Annotated[dict[str, Any], Field(default_factory=dict, max_length=12)]

# Telemetry properties are deliberately narrow.  Event names alone are not a
# sufficient privacy boundary: arbitrary short strings could still contain PII.
EVENT_PROPERTY_KEYS: dict[str, frozenset[str]] = {
    "registration_started": frozenset(),
    "registration_completed": frozenset(),
    "login_completed": frozenset(),
    "news_feed_viewed": frozenset({"source"}),
    "news_card_clicked": frozenset({"news_slug"}),
    "news_detail_viewed": frozenset({"news_slug"}),
    "ai_analysis_viewed": frozenset({"news_slug"}),
    "ai_analysis_expanded": frozenset({"news_slug"}),
    "source_link_clicked": frozenset({"news_slug"}),
    "quote_viewed": frozenset(),
    "search_performed": frozenset(),
    "filter_applied": frozenset({"filter", "value"}),
    "chat_started": frozenset(),
    "chat_message_sent": frozenset(),
    "chat_response_completed": frozenset(),
    "chat_response_failed": frozenset(),
    "feedback_submitted": frozenset({"useful", "factual_error"}),
    "experiment_exposed": frozenset({"experiment_id", "variant"}),
    "research_task_started": frozenset({"task_id", "variant"}),
    "research_task_completed": frozenset({"variant"}),
}


class ProductEventIn(BaseModel):
    event_id: Annotated[str, Field(min_length=8, max_length=64)]
    name: EventName
    occurred_at: datetime
    research_consent_granted_at: datetime | None = None
    anonymous_id: str | None = Field(default=None, min_length=8, max_length=64)
    session_id: Annotated[str, Field(min_length=8, max_length=64)]
    properties: SafeProperties = Field(default_factory=dict)
    schema_version: int = Field(default=1, ge=1, le=1)
    source: Literal["web", "tauri"] = "web"

    @field_validator("properties")
    @classmethod
    def reject_sensitive_or_large_properties(cls, value: dict[str, Any]) -> dict[str, Any]:
        clean: dict[str, Any] = {}
        for key, item in value.items():
            if not key.replace("_", "").isalnum():
                raise ValueError("unsupported analytics property")
            if not isinstance(item, (str, int, float, bool)) or (isinstance(item, str) and len(item) > 120):
                raise ValueError("analytics properties must be short scalar values")
            clean[key] = item
        return clean

    @model_validator(mode="after")
    def validate_event_properties(self):
        allowed = EVENT_PROPERTY_KEYS[self.name]
        unsupported = set(self.properties) - allowed
        if unsupported:
            raise ValueError("unsupported analytics property for event")
        if "news_slug" in self.properties:
            slug = self.properties["news_slug"]
            if not isinstance(slug, str) or not slug or len(slug) > 120 or any(char.isspace() for char in slug):
                raise ValueError("invalid analytics news slug")
        if "source" in self.properties and self.properties["source"] != "public_feed":
            raise ValueError("unsupported analytics source")
        if "filter" in self.properties and self.properties["filter"] not in {"sort", "impact"}:
            raise ValueError("unsupported analytics filter")
        if "value" in self.properties and self.properties["value"] not in {
            "important", "new", "all", "positive", "neutral", "negative"
        }:
            raise ValueError("unsupported analytics filter value")
        if "variant" in self.properties and self.properties["variant"] not in {"control", "treatment"}:
            raise ValueError("unsupported analytics variant")
        if "experiment_id" in self.properties and self.properties["experiment_id"] != "FINPULSE-EXP-002":
            raise ValueError("unsupported analytics experiment")
        if "task_id" in self.properties and self.properties["task_id"] != "research-bond-v1":
            raise ValueError("unsupported analytics task")
        if "useful" in self.properties and not isinstance(self.properties["useful"], bool):
            raise ValueError("analytics useful must be boolean")
        if "factual_error" in self.properties and not isinstance(self.properties["factual_error"], bool):
            raise ValueError("analytics factual_error must be boolean")
        if self.name in {"experiment_exposed", "research_task_started", "research_task_completed"}:
            if self.research_consent_granted_at is None or self.research_consent_granted_at.tzinfo is None:
                raise ValueError("research consent epoch is required")
        elif self.research_consent_granted_at is not None:
            raise ValueError("research consent epoch is only valid for research events")
        return self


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


class ResearchConsentIn(BaseModel):
    anonymous_id: Annotated[str, Field(min_length=8, max_length=64)]


class ResearchConsentOut(BaseModel):
    deletion_token: str
    expires_at: datetime
    granted_at: datetime


class ResearchWithdrawIn(BaseModel):
    anonymous_id: Annotated[str, Field(min_length=8, max_length=64)]
    deletion_token: Annotated[str, Field(min_length=32, max_length=128)]


class ResearchWithdrawOut(BaseModel):
    deleted: bool


class ResearchStartOut(BaseModel):
    experiment_id: str
    variant: Literal["control", "treatment"]
    session_id: str
    task_id: str
    material: str
    question: str
    options: list[dict[str, str]]
    analysis: str | None = None


class ResearchCompleteIn(BaseModel):
    # The UI sends an option ID rather than answer text; only correctness is persisted.
    answer_option: str = Field(min_length=1, max_length=64)
    usefulness_rating: int = Field(ge=1, le=5)
    anonymous_id: str | None = Field(default=None, min_length=8, max_length=64)


class ResearchCompleteOut(BaseModel):
    saved: bool
