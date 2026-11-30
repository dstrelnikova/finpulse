import hashlib
import hmac
import json
import secrets
from uuid import uuid4
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
from app.application.services.research_tasks import EXPERIMENT_ID

from app.infrastructure.database.base import SessionLocal
from app.infrastructure.database.models import (
    AiFeedbackModel,
    ExperimentAssignmentModel,
    ProductEventModel,
    ResearchConsentModel,
    ResearchSessionModel,
)

RESEARCH_EVENT_NAMES = frozenset({"experiment_exposed", "research_task_started", "research_task_completed"})
RESEARCH_RETENTION_DAYS = 90


class ResearchConsentRequired(ValueError):
    pass


class AnalyticsRepositorySQL:
    def __init__(self, session_factory: sessionmaker = SessionLocal):
        self._session_factory = session_factory

    @staticmethod
    def _subject(user_id: int | None, anonymous_id: str | None) -> str | None:
        if user_id is not None:
            return f"user:{user_id}"
        if anonymous_id:
            return f"anonymous:{anonymous_id}"
        return None

    @staticmethod
    def _subject_key(subject: str) -> str:
        return hashlib.sha256(subject.encode()).hexdigest()

    def _lock_subject(self, session, experiment_id: str, subject: str) -> None:
        lock_key = int.from_bytes(
            hashlib.sha256(f"research-consent:{experiment_id}:{subject}".encode()).digest()[:8],
            "big",
            signed=True,
        )
        session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})

    @staticmethod
    def _active_consent(session, experiment_id: str, subject_key: str, now: datetime) -> bool:
        return (
            session.query(ResearchConsentModel)
            .filter(
                ResearchConsentModel.experiment_id == experiment_id,
                ResearchConsentModel.subject_key == subject_key,
                ResearchConsentModel.status == "active",
                ResearchConsentModel.expires_at > now,
            )
            .one_or_none()
            is not None
        )

    def record(self, *, event: dict, user_id: int | None) -> bool:
        with self._session_factory() as session:
            try:
                if event["name"] in RESEARCH_EVENT_NAMES:
                    subject = self._subject(None, event.get("anonymous_id"))
                    if not subject:
                        raise ResearchConsentRequired("research consent is required")
                    self._lock_subject(session, EXPERIMENT_ID, subject)
                    consent = session.query(ResearchConsentModel).filter(
                        ResearchConsentModel.experiment_id == EXPERIMENT_ID,
                        ResearchConsentModel.subject_key == self._subject_key(subject),
                        ResearchConsentModel.status == "active",
                        ResearchConsentModel.expires_at > datetime.now(UTC),
                    ).one_or_none()
                    event_granted_at = event.get("research_consent_granted_at")
                    if (
                        not consent
                        or event_granted_at != consent.granted_at
                        or event["occurred_at"] < consent.granted_at
                    ):
                        raise ResearchConsentRequired("research consent is required")
                row = ProductEventModel(
                    event_id=event["event_id"], name=event["name"], occurred_at=event["occurred_at"],
                    user_id=None if event["name"] in RESEARCH_EVENT_NAMES else user_id,
                    anonymous_id=event.get("anonymous_id"), session_id=event["session_id"],
                    properties_json=json.dumps(event.get("properties", {}), ensure_ascii=False),
                    schema_version=event["schema_version"], source=event["source"],
                )
                session.add(row)
                session.commit()
                return True
            except ResearchConsentRequired:
                session.rollback()
                raise
            except IntegrityError:
                session.rollback()
                return False

    def assignment(self, experiment_id: str, subject: str) -> str:
        subject_key = self._subject_key(subject)
        with self._session_factory() as session:
            self._lock_subject(session, experiment_id, subject)
            if not self._active_consent(session, experiment_id, subject_key, datetime.now(UTC)):
                raise ResearchConsentRequired("research consent is required")
            existing = session.query(ExperimentAssignmentModel).filter_by(
                experiment_id=experiment_id, subject_key=subject_key
            ).one_or_none()
            if existing:
                return existing.variant
            variant = "treatment" if int(subject_key[:8], 16) % 2 else "control"
            try:
                session.add(ExperimentAssignmentModel(
                    experiment_id=experiment_id, subject_key=subject_key, variant=variant
                ))
                session.commit()
                return variant
            except IntegrityError:
                session.rollback()
                return session.query(ExperimentAssignmentModel).filter_by(
                    experiment_id=experiment_id, subject_key=subject_key
                ).one().variant

    def grant_research_consent(self, experiment_id: str, subject: str) -> tuple[str, datetime, datetime]:
        now = datetime.now(UTC)
        deletion_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(deletion_token.encode()).hexdigest()
        subject_key = self._subject_key(subject)
        with self._session_factory() as session:
            self._lock_subject(session, experiment_id, subject)
            row = session.query(ResearchConsentModel).filter_by(
                experiment_id=experiment_id, subject_key=subject_key
            ).one_or_none()
            if row:
                if now <= row.granted_at:
                    now = row.granted_at + timedelta(microseconds=1)
                expires_at = now + timedelta(days=RESEARCH_RETENTION_DAYS)
                row.status = "active"
                row.deletion_token_hash = token_hash
                row.granted_at = now
                row.withdrawn_at = None
                row.expires_at = expires_at
            else:
                expires_at = now + timedelta(days=RESEARCH_RETENTION_DAYS)
                session.add(
                    ResearchConsentModel(
                        experiment_id=experiment_id,
                        subject_key=subject_key,
                        status="active",
                        deletion_token_hash=token_hash,
                        granted_at=now,
                        expires_at=expires_at,
                    )
                )
            session.commit()
        return deletion_token, expires_at, now

    def overview(self, days: int) -> dict:
        end = datetime.now(UTC)
        start = end - timedelta(days=days)
        with self._session_factory() as session:
            # Fetch only fields needed by aggregates, avoiding ORM objects and unused JSON payloads.
            events = session.query(
                ProductEventModel.name, ProductEventModel.occurred_at, ProductEventModel.user_id,
                ProductEventModel.anonymous_id, ProductEventModel.session_id,
            ).filter(
                ProductEventModel.occurred_at > start, ProductEventModel.occurred_at <= end,
                ProductEventModel.created_at > end - timedelta(days=RESEARCH_RETENTION_DAYS),
            ).all()
            feedback = session.query(AiFeedbackModel).filter(
                AiFeedbackModel.created_at > start, AiFeedbackModel.created_at <= end
            ).all()
            research = session.query(ResearchSessionModel).filter(
                ResearchSessionModel.experiment_id == EXPERIMENT_ID,
                ResearchSessionModel.started_at > start, ResearchSessionModel.started_at <= end
            ).all()
        subjects = {
            f"u:{e.user_id}" if e.user_id else f"a:{e.anonymous_id}"
            for e in events
            if e.user_id or e.anonymous_id
        }
        sessions = {e.session_id for e in events}

        def people_for(name: str) -> set[str]:
            return {
                f"u:{e.user_id}" if e.user_id else f"a:{e.anonymous_id}"
                for e in events
                if e.name == name and (e.user_id or e.anonymous_id)
            }
        funnel = self._ordered_funnel(
            events,
            [
                ("News feed", {"news_feed_viewed"}),
                ("AI analysis viewed", {"ai_analysis_viewed"}),
                ("Meaningful scenario", {"source_link_clicked", "feedback_submitted", "research_task_completed"}),
            ],
        )
        analysis = people_for("ai_analysis_viewed")
        activated_users = int(funnel[-1]["users"])
        registrations = len(people_for("registration_completed"))
        responses = [e for e in events if e.name in {"chat_response_completed", "chat_response_failed"}]
        completed_research = [row for row in research if row.completed_at is not None]
        variants = []
        for variant in ("control", "treatment"):
            rows = [row for row in research if row.variant == variant]
            finished = [row for row in rows if row.completed_at is not None]
            variants.append(
                {
                    "variant": variant,
                    "started": len(rows),
                    "completed": len(finished),
                    "median_seconds": self._median([row.completion_seconds for row in finished]),
                    "accuracy": (
                        round(sum(bool(row.answer_correct) for row in finished) / len(finished), 4)
                        if finished else None
                    ),
                }
            )
        return {
            "period_start": start, "period_end": end, "active_users": len(subjects), "sessions": len(sessions),
            "new_registrations": registrations, "activated_users": activated_users,
            "activation_rate": round(activated_users / len(subjects), 4) if subjects else None,
            "ai_analysis_views": len(analysis),
            "ai_success_rate": (
                round(sum(e.name == "chat_response_completed" for e in responses) / len(responses), 4)
                if responses else None
            ),
            "funnel": funnel,
            "feedback_responses": len(feedback),
            "feedback_useful_rate": (
                round(sum(bool(row.useful) for row in feedback) / len(feedback), 4) if feedback else None
            ),
            "factual_error_reports": sum(bool(row.factual_error) for row in feedback),
            "research_started": len(research),
            "research_completed": len(completed_research),
            "experiment_variants": variants,
        }

    def save_feedback(self, *, user_id: int, news_slug: str, useful: bool, factual_error: bool) -> None:
        with self._session_factory() as session:
            row = session.query(AiFeedbackModel).filter_by(user_id=user_id, news_slug=news_slug).one_or_none()
            if row:
                row.useful = useful
                row.factual_error = factual_error
            else:
                session.add(
                    AiFeedbackModel(
                        user_id=user_id,
                        news_slug=news_slug,
                        useful=useful,
                        factual_error=factual_error,
                    )
                )
            session.commit()

    def delete_feedback(self, *, user_id: int, news_slug: str) -> bool:
        with self._session_factory() as session:
            row = session.query(AiFeedbackModel).filter_by(user_id=user_id, news_slug=news_slug).one_or_none()
            if row is None:
                return False
            session.delete(row)
            session.commit()
            return True

    def start_research(
        self, *, experiment_id: str, variant: str, news_slug: str, user_id: int | None, anonymous_id: str | None
    ) -> str:
        session_id = str(uuid4())
        with self._session_factory() as session:
            subject = f"user:{user_id}" if user_id is not None else f"anonymous:{anonymous_id}"
            self._lock_subject(session, experiment_id, subject)
            if not self._active_consent(session, experiment_id, self._subject_key(subject), datetime.now(UTC)):
                raise ResearchConsentRequired("research consent is required")
            query = session.query(ResearchSessionModel).filter_by(experiment_id=experiment_id, news_slug=news_slug)
            query = query.filter_by(user_id=user_id) if user_id is not None else query.filter_by(
                user_id=None, anonymous_id=anonymous_id
            )
            existing = query.order_by(ResearchSessionModel.started_at).first()
            if existing:
                if existing.completed_at is not None or datetime.now(UTC) - existing.started_at > timedelta(hours=1):
                    raise ValueError("participation already completed or expired")
                return existing.id
            session.add(
                ResearchSessionModel(
                    id=session_id,
                    experiment_id=experiment_id,
                    variant=variant,
                    news_slug=news_slug,
                    user_id=user_id,
                    anonymous_id=anonymous_id,
                )
            )
            session.commit()
        return session_id

    def get_research_session(self, session_id: str) -> ResearchSessionModel | None:
        with self._session_factory() as session:
            return session.get(ResearchSessionModel, session_id)

    def complete_research(
        self,
        *,
        session_id: str,
        answer_correct: bool,
        usefulness_rating: int,
        user_id: int | None,
        anonymous_id: str | None,
    ) -> bool:
        with self._session_factory() as session:
            # Resolve the participant before taking row locks so completion and
            # withdrawal acquire locks in the same order: participant, then row.
            row = session.get(ResearchSessionModel, session_id)
            if not row or row.completed_at is not None:
                return False
            subject = self._subject(row.user_id, row.anonymous_id)
            if not subject:
                return False
            self._lock_subject(session, row.experiment_id, subject)
            # Serialize competing completions after acquiring the shared subject lock.
            row = session.query(ResearchSessionModel).filter_by(id=session_id).with_for_update().one_or_none()
            if not row or row.completed_at is not None or self._subject(row.user_id, row.anonymous_id) != subject:
                return False
            if row.user_id is not None and row.user_id != user_id:
                return False
            if row.user_id is None and (not anonymous_id or row.anonymous_id != anonymous_id):
                return False
            if not self._active_consent(session, row.experiment_id, self._subject_key(subject), datetime.now(UTC)):
                return False
            completed_at = datetime.now(UTC)
            completion_seconds = int((completed_at - row.started_at).total_seconds())
            if completion_seconds < 0 or completion_seconds > 3600:
                return False
            row.completed_at = completed_at
            row.completion_seconds = min(max(completion_seconds, 0), 3600)
            row.answer_correct = answer_correct
            row.usefulness_rating = usefulness_rating
            session.commit()
            return True

    def withdraw_research_consent(
        self, *, experiment_id: str, user_id: int | None, anonymous_id: str | None, deletion_token: str
    ) -> bool:
        subject = self._subject(user_id, anonymous_id)
        if not subject:
            return False
        subject_key = self._subject_key(subject)
        with self._session_factory() as session:
            self._lock_subject(session, experiment_id, subject)
            consent = session.query(ResearchConsentModel).filter_by(
                experiment_id=experiment_id, subject_key=subject_key
            ).with_for_update().one_or_none()
            if not consent or consent.status != "active" or not hmac.compare_digest(
                consent.deletion_token_hash, hashlib.sha256(deletion_token.encode()).hexdigest()
            ):
                return False
            now = datetime.now(UTC)
            event_scope = [ProductEventModel.name.in_(RESEARCH_EVENT_NAMES)]
            if user_id is not None:
                # The authenticated consent is bound to user:<id>; a request-supplied
                # browser ID is not proof of ownership of anonymous participant rows.
                event_scope.append(ProductEventModel.user_id == user_id)
                session_scope = ResearchSessionModel.user_id == user_id
            else:
                event_scope.append(ProductEventModel.anonymous_id == anonymous_id)
                session_scope = ResearchSessionModel.anonymous_id == anonymous_id
            session.query(ProductEventModel).filter(*event_scope).delete(synchronize_session=False)
            session.query(ResearchSessionModel).filter(
                ResearchSessionModel.experiment_id == experiment_id, session_scope
            ).delete(synchronize_session=False)
            session.query(ExperimentAssignmentModel).filter_by(
                experiment_id=experiment_id, subject_key=subject_key
            ).delete(synchronize_session=False)
            consent.status = "withdrawn"
            consent.withdrawn_at = now
            session.commit()
            return True

    def purge_expired_research_data(self, now: datetime | None = None) -> dict[str, int]:
        now = now or datetime.now(UTC)
        cutoff = now - timedelta(days=RESEARCH_RETENTION_DAYS)
        with self._session_factory() as session:
            counts = {
                "product_events": session.query(ProductEventModel)
                .filter(ProductEventModel.created_at <= cutoff)
                .delete(synchronize_session=False),
                "research_sessions": session.query(ResearchSessionModel).filter(
                    ResearchSessionModel.started_at <= cutoff
                ).delete(synchronize_session=False),
                "ai_feedback": session.query(AiFeedbackModel).filter(AiFeedbackModel.created_at <= cutoff).delete(
                    synchronize_session=False
                ),
                "assignments": session.query(ExperimentAssignmentModel).filter(
                    ExperimentAssignmentModel.assigned_at <= cutoff
                ).delete(synchronize_session=False),
                "consents": session.query(ResearchConsentModel).filter(ResearchConsentModel.expires_at <= now).delete(
                    synchronize_session=False
                ),
            }
            session.commit()
            return counts

    @staticmethod
    def _funnel(steps: list[tuple[str, set[str]]]) -> list[dict]:
        previous: set[str] | None = None
        result = []
        for label, users in steps:
            eligible = users if previous is None else users & previous
            conversion = len(eligible) / len(previous) if previous else None
            result.append(
                {
                    "step": label,
                    "users": len(eligible),
                    "conversion_from_previous": round(conversion, 4) if conversion is not None else None,
                }
            )
            previous = eligible
        return result

    @staticmethod
    def _ordered_funnel(events: list[ProductEventModel], steps: list[tuple[str, set[str]]]) -> list[dict]:
        """Counts a stage only when it occurred after the preceding stage for the same subject."""
        timelines: dict[str, list[ProductEventModel]] = {}
        for event in events:
            subject = f"u:{event.user_id}" if event.user_id else f"a:{event.anonymous_id}"
            if event.user_id or event.anonymous_id:
                timelines.setdefault(subject, []).append(event)
        previous: dict[str, datetime] = {}
        output: list[dict] = []
        for stage_index, (label, names) in enumerate(steps):
            current: dict[str, datetime] = {}
            for subject, timeline in timelines.items():
                if stage_index > 0 and subject not in previous:
                    continue
                after = previous.get(subject)
                matching = [
                    event.occurred_at
                    for event in timeline
                    if event.name in names and (after is None or event.occurred_at >= after)
                ]
                if matching:
                    current[subject] = min(matching)
            conversion = len(current) / len(previous) if previous else None
            output.append(
                {
                    "step": label,
                    "users": len(current),
                    "conversion_from_previous": round(conversion, 4) if conversion is not None else None,
                }
            )
            previous = current
        return output

    @staticmethod
    def _median(values: list[int | None]) -> float | None:
        valid = sorted(value for value in values if value is not None)
        if not valid:
            return None
        middle = len(valid) // 2
        return float(valid[middle]) if len(valid) % 2 else (valid[middle - 1] + valid[middle]) / 2
