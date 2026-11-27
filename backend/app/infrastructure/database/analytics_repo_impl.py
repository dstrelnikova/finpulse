import hashlib
import json
from uuid import uuid4
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.infrastructure.database.base import SessionLocal
from app.infrastructure.database.models import (
    AiFeedbackModel,
    ExperimentAssignmentModel,
    ProductEventModel,
    ResearchSessionModel,
)


class AnalyticsRepositorySQL:
    def __init__(self, session_factory: sessionmaker = SessionLocal):
        self._session_factory = session_factory

    def record(self, *, event: dict, user_id: int | None) -> bool:
        row = ProductEventModel(
            event_id=event["event_id"], name=event["name"], occurred_at=event["occurred_at"],
            user_id=user_id, anonymous_id=event.get("anonymous_id"), session_id=event["session_id"],
            properties_json=json.dumps(event.get("properties", {}), ensure_ascii=False),
            schema_version=event["schema_version"], source=event["source"],
        )
        with self._session_factory() as session:
            try:
                session.add(row)
                session.commit()
                return True
            except IntegrityError:
                session.rollback()
                return False

    def assignment(self, experiment_id: str, subject: str) -> str:
        subject_key = hashlib.sha256(subject.encode()).hexdigest()
        with self._session_factory() as session:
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

    def overview(self, days: int) -> dict:
        end = datetime.now(UTC)
        start = end - timedelta(days=days)
        with self._session_factory() as session:
            events = session.query(ProductEventModel).filter(
                ProductEventModel.occurred_at >= start, ProductEventModel.occurred_at <= end
            ).all()
            feedback = session.query(AiFeedbackModel).filter(
                AiFeedbackModel.created_at >= start, AiFeedbackModel.created_at <= end
            ).all()
            research = session.query(ResearchSessionModel).filter(
                ResearchSessionModel.started_at >= start, ResearchSessionModel.started_at <= end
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

    def start_research(
        self, *, experiment_id: str, variant: str, news_slug: str, user_id: int | None, anonymous_id: str | None
    ) -> str:
        session_id = str(uuid4())
        with self._session_factory() as session:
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
            row = session.get(ResearchSessionModel, session_id)
            if not row or row.completed_at is not None:
                return False
            if row.user_id is not None and row.user_id != user_id:
                return False
            if row.user_id is None and (not anonymous_id or row.anonymous_id != anonymous_id):
                return False
            completed_at = datetime.now(UTC)
            completion_seconds = int((completed_at - row.started_at).total_seconds())
            row.completed_at = completed_at
            row.completion_seconds = min(max(completion_seconds, 0), 3600)
            row.answer_correct = answer_correct
            row.usefulness_rating = usefulness_rating
            session.commit()
            return True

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
        for label, names in steps:
            current: dict[str, datetime] = {}
            for subject, timeline in timelines.items():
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
