from sqlalchemy import (
    ARRAY,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    Index,
)

from app.core.constants import MARKET_RU
from app.infrastructure.database.base import Base


class UserModel(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)

    market = Column(String, nullable=False, server_default=MARKET_RU)

    investment_horizon = Column(String, nullable=True)  # short | mid | long
    experience_level = Column(String, nullable=True)  # beginner | intermediate | pro
    risk_level = Column(String, nullable=True)  # low | medium | high

    tickers = Column(ARRAY(String), nullable=False, server_default="{}")
    sectors = Column(ARRAY(String), nullable=False, server_default="{}")

    refresh_token = Column(String, nullable=True)
    refresh_token_expires_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ChatMessageModel(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    chat_id = Column(Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True)

    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (CheckConstraint("role IN ('user', 'FinPulse')", name="chat_messages_role_check"),)


class ChatSessionModel(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    title = Column(String(120), nullable=False)
    topic = Column(String(120), nullable=True)
    is_default = Column(Boolean, nullable=False, server_default="false")

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class NewsCacheModel(Base):
    __tablename__ = "news_cache"

    id = Column(Integer, primary_key=True, index=True)

    cache_date = Column(Date, nullable=False, index=True)
    market = Column(String, nullable=False)
    category = Column(String, nullable=False)
    url = Column(String, nullable=False)
    source = Column(String, nullable=False)
    title = Column(String, nullable=False)

    payload_json = Column(Text, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (UniqueConstraint("cache_date", "category", "url", name="uq_news_cache_day_cat_url"),)


class RoleModel(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False, index=True)  # user|pro|admin


class PermissionModel(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, nullable=False, index=True)  # "chat:use"


class UserRoleModel(Base):
    __tablename__ = "user_roles"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)

    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_role"),)


class RolePermissionModel(Base):
    __tablename__ = "role_permissions"

    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id = Column(Integer, ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True)

    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_perm"),)


class News(Base):
    __tablename__ = "news"

    id = Column(Integer, primary_key=True, index=True)

    # Метаданные статьи
    title = Column(String(512), nullable=False)
    slug = Column(String(512), nullable=False, index=True)

    source = Column(String(256), nullable=False)
    url = Column(Text, nullable=False, unique=True)  # чтобы не дублировать одну статью

    # Дата (если у вас есть только date), можно хранить как asof
    asof = Column(Date, nullable=True)

    # Категоризация
    market = Column(String(64), nullable=True)
    category = Column(String(64), nullable=True, index=True)

    # Нормализованный payload суммаризации (JSON строкой)
    payload_json = Column(Text, nullable=False)

    # Публичность (для /public/news)
    is_public = Column(Boolean, nullable=False, server_default="true", index=True)

    # Технические поля
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        # Для быстрых выборок "последние публичные"
        Index("ix_news_public_created", "is_public", "created_at"),
    )


class ProductEventModel(Base):
    """Privacy-minimised product telemetry; event properties are a small JSON object."""

    __tablename__ = "product_events"

    id = Column(Integer, primary_key=True)
    event_id = Column(String(64), nullable=False, unique=True, index=True)
    name = Column(String(64), nullable=False, index=True)
    occurred_at = Column(DateTime(timezone=True), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    anonymous_id = Column(String(64), nullable=True, index=True)
    session_id = Column(String(64), nullable=False, index=True)
    properties_json = Column(Text, nullable=False, server_default="{}")
    schema_version = Column(Integer, nullable=False, server_default="1")
    source = Column(String(32), nullable=False, server_default="web")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index("ix_product_events_name_occurred", "name", "occurred_at"),
        CheckConstraint("length(name) > 0", name="product_events_name_nonempty"),
    )


class ExperimentAssignmentModel(Base):
    """One stable variant per experiment and pseudonymous participant."""

    __tablename__ = "experiment_assignments"

    id = Column(Integer, primary_key=True)
    experiment_id = Column(String(64), nullable=False, index=True)
    subject_key = Column(String(64), nullable=False)
    variant = Column(String(16), nullable=False)
    assigned_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("experiment_id", "subject_key", name="uq_experiment_subject"),
        CheckConstraint("variant IN ('control', 'treatment')", name="experiment_variant_check"),
    )


class AiFeedbackModel(Base):
    """Structured feedback only; free-text is deliberately excluded from the MVP."""

    __tablename__ = "ai_feedback"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    news_slug = Column(String(512), nullable=False, index=True)
    useful = Column(Boolean, nullable=False)
    factual_error = Column(Boolean, nullable=False, server_default="false")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)

    __table_args__ = (UniqueConstraint("user_id", "news_slug", name="uq_ai_feedback_user_news"),)


class ResearchSessionModel(Base):
    """Pilot research outcomes without answer text or other sensitive free-form data."""

    __tablename__ = "research_sessions"

    id = Column(String(64), primary_key=True)
    experiment_id = Column(String(64), nullable=False, index=True)
    variant = Column(String(16), nullable=False)
    news_slug = Column(String(512), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    anonymous_id = Column(String(64), nullable=True, index=True)
    started_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    completion_seconds = Column(Integer, nullable=True)
    answer_correct = Column(Boolean, nullable=True)
    usefulness_rating = Column(Integer, nullable=True)

    __table_args__ = (
        CheckConstraint("variant IN ('control', 'treatment')", name="research_variant_check"),
        CheckConstraint("completion_seconds IS NULL OR completion_seconds >= 0", name="research_duration_check"),
        CheckConstraint(
            "usefulness_rating IS NULL OR usefulness_rating BETWEEN 1 AND 5",
            name="research_rating_check",
        ),
    )


class ResearchConsentModel(Base):
    """Pseudonymous, time-limited consent state for the voluntary research pilot."""

    __tablename__ = "research_consents"

    id = Column(Integer, primary_key=True)
    experiment_id = Column(String(64), nullable=False, index=True)
    subject_key = Column(String(64), nullable=False)
    status = Column(String(16), nullable=False)
    deletion_token_hash = Column(String(64), nullable=False)
    granted_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    withdrawn_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)

    __table_args__ = (
        UniqueConstraint("experiment_id", "subject_key", name="uq_research_consent_subject"),
        CheckConstraint("status IN ('active', 'withdrawn')", name="research_consent_status_check"),
    )
