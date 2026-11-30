"""Real persistence tests; require an explicitly isolated PostgreSQL database."""
import os
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event as sqlalchemy_event
from sqlalchemy.orm import sessionmaker

from app.infrastructure.database.base import Base
from app.infrastructure.database.analytics_repo_impl import AnalyticsRepositorySQL, ResearchConsentRequired
from app.infrastructure.database.models import (
    AiFeedbackModel,
    ChatMessageModel,
    ChatSessionModel,
    ExperimentAssignmentModel,
    ProductEventModel,
    ResearchConsentModel,
    ResearchSessionModel,
    RoleModel,
    UserRoleModel,
    UserModel,
)
from app.infrastructure.database.user_repo_impl import UserRepositorySQL


@pytest.fixture
def sql_repo():
    url = os.environ.get("FINPULSE_TEST_DATABASE_URL")
    if not url:
        pytest.skip("FINPULSE_TEST_DATABASE_URL is required for isolated PostgreSQL tests")
    engine = create_engine(url)
    schema = "test_" + uuid4().hex
    with engine.begin() as connection:
        connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    scoped = engine.execution_options(schema_translate_map={None: schema})
    try:
        Base.metadata.create_all(scoped)
        yield AnalyticsRepositorySQL(sessionmaker(bind=scoped, expire_on_commit=False))
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        engine.dispose()


def test_event_idempotency_and_rollback(sql_repo):
    event = dict(event_id="event-test-123", name="news_feed_viewed", occurred_at=datetime.now(UTC),
                 anonymous_id="anonymous-123", session_id="session-123", properties={}, schema_version=1, source="web")
    assert sql_repo.record(event=event, user_id=None)
    assert not sql_repo.record(event=event, user_id=None)
    assert sql_repo.record(event={**event, "event_id": "event-test-456"}, user_id=None)
    assert sql_repo.overview(7)["active_users"] == 1


def test_assignment_survives_concurrent_requests(sql_repo):
    sql_repo.grant_research_consent("experiment", "anonymous:123")
    with ThreadPoolExecutor(max_workers=4) as pool:
        variants = list(pool.map(lambda _: sql_repo.assignment("experiment", "anonymous:123"), range(8)))
    assert len(set(variants)) == 1


def test_completion_ownership_and_single_winner(sql_repo):
    sql_repo.grant_research_consent("experiment", "anonymous:owner-123")
    session_id = sql_repo.start_research(experiment_id="experiment", variant="control", news_slug="test-news",
                                         user_id=None, anonymous_id="owner-123")
    params = dict(session_id=session_id, answer_correct=True, usefulness_rating=4, user_id=None)
    assert not sql_repo.complete_research(**params, anonymous_id="stranger-123")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: sql_repo.complete_research(**params, anonymous_id="owner-123"), range(8)))
    assert sum(results) == 1
    stored = sql_repo.get_research_session(session_id)
    assert stored.answer_correct is True
    assert stored.completion_seconds >= 0


@pytest.fixture
def persisted_users(sql_repo):
    with sql_repo._session_factory() as session:
        users = [UserModel(name=f"Test {n}", email=f"sql-test-{n}@example.invalid", password_hash="test-only")
                 for n in range(2)]
        session.add_all(users)
        session.commit()
        return [user.id for user in users]


def test_authenticated_completion_rejects_other_user_and_replay(sql_repo, persisted_users):
    owner, other = persisted_users
    sql_repo.grant_research_consent("experiment", f"user:{owner}")
    session_id = sql_repo.start_research(experiment_id="experiment", variant="control", news_slug="test-news",
                                         user_id=owner, anonymous_id="browser-id")
    params = dict(session_id=session_id, answer_correct=False, usefulness_rating=2, anonymous_id="browser-id")
    assert not sql_repo.complete_research(**params, user_id=other)
    assert not sql_repo.complete_research(**params, user_id=None)
    assert sql_repo.get_research_session(session_id).completed_at is None
    assert sql_repo.complete_research(**params, user_id=owner)
    assert not sql_repo.complete_research(**params, user_id=owner)
    assert sql_repo.get_research_session(session_id).answer_correct is False


def test_feedback_updates_existing_rating_and_isolates_users(sql_repo, persisted_users):
    owner, other = persisted_users
    sql_repo.save_feedback(user_id=owner, news_slug="test-news", useful=True, factual_error=False)
    sql_repo.save_feedback(user_id=owner, news_slug="test-news", useful=False, factual_error=True)
    sql_repo.save_feedback(user_id=other, news_slug="test-news", useful=True, factual_error=False)
    with sql_repo._session_factory() as session:
        rows = session.query(AiFeedbackModel).all()
        assert len(rows) == 2
        ratings = {row.user_id: (row.useful, row.factual_error) for row in rows}
        assert ratings == {owner: (False, True), other: (True, False)}


def test_feedback_deletion_removes_only_requesting_users_row(sql_repo, persisted_users):
    owner, other = persisted_users
    sql_repo.save_feedback(user_id=owner, news_slug="delete-me", useful=True, factual_error=False)
    sql_repo.save_feedback(user_id=other, news_slug="delete-me", useful=False, factual_error=True)

    assert sql_repo.delete_feedback(user_id=owner, news_slug="delete-me")
    assert not sql_repo.delete_feedback(user_id=owner, news_slug="delete-me")
    with sql_repo._session_factory() as session:
        assert session.query(AiFeedbackModel).filter_by(user_id=owner, news_slug="delete-me").one_or_none() is None
        retained = session.query(AiFeedbackModel).filter_by(user_id=other, news_slug="delete-me").one()
        assert retained.useful is False
        assert retained.factual_error is True


def test_account_deletion_cascades_owned_rows_but_preserves_other_users_and_product_event(sql_repo, persisted_users):
    owner, other = persisted_users
    with sql_repo._session_factory() as session:
        session.add_all([
            AiFeedbackModel(user_id=owner, news_slug="account-delete", useful=True, factual_error=False),
            AiFeedbackModel(user_id=other, news_slug="account-delete", useful=False, factual_error=True),
        ])
        session.add_all([
            ProductEventModel(
                event_id="account-delete-event", name="news_detail_viewed", occurred_at=datetime.now(UTC),
                user_id=owner, anonymous_id="product-anonymous-owner", session_id="account-session-owner",
                properties_json="{}", schema_version=1, source="web",
            ),
            ProductEventModel(
                event_id="other-account-event", name="news_detail_viewed", occurred_at=datetime.now(UTC),
                user_id=other, anonymous_id="product-anonymous-other", session_id="account-session-other",
                properties_json="{}", schema_version=1, source="web",
            ),
        ])
        role = RoleModel(name="account-delete-test-role")
        session.add(role)
        session.flush()
        session.add(UserRoleModel(user_id=owner, role_id=role.id))
        chat = ChatSessionModel(owner_id=owner, title="test-only", is_default=True)
        session.add(chat)
        session.flush()
        session.add(ChatMessageModel(
            user_id=owner, chat_id=chat.id, role="user", content="", timestamp=datetime.now(UTC),
        ))
        session.commit()

    assert UserRepositorySQL(sql_repo._session_factory).delete(owner)
    with sql_repo._session_factory() as session:
        assert session.get(UserModel, owner) is None
        assert session.get(UserModel, other) is not None
        assert session.query(AiFeedbackModel).filter_by(user_id=owner).one_or_none() is None
        assert session.query(AiFeedbackModel).filter_by(user_id=other, news_slug="account-delete").one()
        assert session.query(ChatSessionModel).filter_by(owner_id=owner).one_or_none() is None
        assert session.query(ChatMessageModel).filter_by(user_id=owner).one_or_none() is None
        assert session.query(UserRoleModel).filter_by(user_id=owner).one_or_none() is None
        retained_event = session.query(ProductEventModel).filter_by(event_id="account-delete-event").one()
        assert retained_event.user_id is None
        assert retained_event.anonymous_id == "product-anonymous-owner"
        assert session.query(ProductEventModel).filter_by(event_id="other-account-event").one().user_id == other


def test_expired_research_is_not_saved(sql_repo):
    sql_repo.grant_research_consent("experiment", "anonymous:owner-123")
    session_id = sql_repo.start_research(experiment_id="experiment", variant="control", news_slug="research-bond-v1",
                                         user_id=None, anonymous_id="owner-123")
    with sql_repo._session_factory() as session:
        session.get(ResearchSessionModel, session_id).started_at = datetime.now(UTC) - timedelta(hours=2)
        session.commit()
    assert not sql_repo.complete_research(session_id=session_id, answer_correct=True, usefulness_rating=5,
                                          user_id=None, anonymous_id="owner-123")
    assert sql_repo.get_research_session(session_id).completed_at is None


def test_parallel_starts_resume_one_session_and_completed_participant_cannot_restart(sql_repo):
    sql_repo.grant_research_consent("FINPULSE-EXP-002", "anonymous:owner-123")
    params = dict(experiment_id="FINPULSE-EXP-002", variant="control", news_slug="research-bond-v1",
                  user_id=None, anonymous_id="owner-123")
    with ThreadPoolExecutor(max_workers=4) as pool:
        sessions = list(pool.map(lambda _: sql_repo.start_research(**params), range(8)))
    assert len(set(sessions)) == 1
    assert sql_repo.complete_research(session_id=sessions[0], answer_correct=True, usefulness_rating=3,
                                      user_id=None, anonymous_id="owner-123")
    with pytest.raises(ValueError, match="already completed"):
        sql_repo.start_research(**params)


def test_withdrawal_requires_secret_deletes_research_rows_and_blocks_late_events(sql_repo):
    anonymous_id = "participant-123"
    subject = f"anonymous:{anonymous_id}"
    deletion_token, _, granted_at = sql_repo.grant_research_consent("FINPULSE-EXP-002", subject)
    session_id = sql_repo.start_research(
        experiment_id="FINPULSE-EXP-002", variant="control", news_slug="research-bond-v1",
        user_id=None, anonymous_id=anonymous_id,
    )
    research_event = dict(
        event_id="research-event-123", name="research_task_started", occurred_at=granted_at,
        research_consent_granted_at=granted_at,
        anonymous_id=anonymous_id, session_id="session-123", properties={}, schema_version=1, source="web",
    )
    assert sql_repo.record(event=research_event, user_id=None)
    assert not sql_repo.withdraw_research_consent(
        experiment_id="FINPULSE-EXP-002", user_id=None, anonymous_id=anonymous_id, deletion_token="wrong-token"
    )
    assert sql_repo.get_research_session(session_id) is not None
    assert sql_repo.withdraw_research_consent(
        experiment_id="FINPULSE-EXP-002", user_id=None, anonymous_id=anonymous_id, deletion_token=deletion_token
    )
    with sql_repo._session_factory() as session:
        assert session.query(ResearchSessionModel).filter_by(id=session_id).one_or_none() is None
        assert session.query(ProductEventModel).filter_by(event_id="research-event-123").one_or_none() is None
        consent = session.query(ResearchConsentModel).filter_by(experiment_id="FINPULSE-EXP-002").one()
        assert consent.status == "withdrawn"
    with pytest.raises(ResearchConsentRequired):
        sql_repo.record(event={**research_event, "event_id": "research-event-456"}, user_id=None)


def test_authenticated_withdrawal_cannot_delete_another_anonymous_participant(sql_repo, persisted_users):
    owner_id, _ = persisted_users
    owner_token, _, _ = sql_repo.grant_research_consent("FINPULSE-EXP-002", f"user:{owner_id}")
    owner_session = sql_repo.start_research(
        experiment_id="FINPULSE-EXP-002", variant="control", news_slug="research-bond-v1",
        user_id=owner_id, anonymous_id="owner-browser-123",
    )
    victim_id = "victim-anonymous-123"
    victim_token, _, victim_granted_at = sql_repo.grant_research_consent("FINPULSE-EXP-002", f"anonymous:{victim_id}")
    victim_session = sql_repo.start_research(
        experiment_id="FINPULSE-EXP-002", variant="control", news_slug="research-bond-v1",
        user_id=None, anonymous_id=victim_id,
    )
    victim_event = dict(
        event_id="victim-research-event-123", name="research_task_started", occurred_at=victim_granted_at,
        research_consent_granted_at=victim_granted_at,
        anonymous_id=victim_id, session_id="victim-session-123", properties={}, schema_version=1, source="web",
    )
    assert sql_repo.record(event=victim_event, user_id=None)

    assert sql_repo.withdraw_research_consent(
        experiment_id="FINPULSE-EXP-002", user_id=owner_id,
        anonymous_id=victim_id, deletion_token=owner_token,
    )

    with sql_repo._session_factory() as session:
        assert session.get(ResearchSessionModel, owner_session) is None
        assert session.get(ResearchSessionModel, victim_session) is not None
        assert session.query(ProductEventModel).filter_by(event_id="victim-research-event-123").one_or_none()
        victim_consent = session.query(ResearchConsentModel).filter_by(
            experiment_id="FINPULSE-EXP-002", subject_key=sql_repo._subject_key(f"anonymous:{victim_id}"),
        ).one()
        assert victim_consent.status == "active"
    assert sql_repo.withdraw_research_consent(
        experiment_id="FINPULSE-EXP-002", user_id=None,
        anonymous_id=victim_id, deletion_token=victim_token,
    )


def test_explicit_reconsent_is_required_before_a_new_research_session(sql_repo):
    anonymous_id = "participant-123"
    subject = f"anonymous:{anonymous_id}"
    deletion_token, _, _ = sql_repo.grant_research_consent("FINPULSE-EXP-002", subject)
    assert sql_repo.withdraw_research_consent(
        experiment_id="FINPULSE-EXP-002", user_id=None, anonymous_id=anonymous_id, deletion_token=deletion_token
    )
    with pytest.raises(ResearchConsentRequired):
        sql_repo.start_research(
            experiment_id="FINPULSE-EXP-002", variant="control", news_slug="research-bond-v1",
            user_id=None, anonymous_id=anonymous_id,
        )
    sql_repo.grant_research_consent("FINPULSE-EXP-002", subject)
    assert sql_repo.start_research(
        experiment_id="FINPULSE-EXP-002", variant="control", news_slug="research-bond-v1",
        user_id=None, anonymous_id=anonymous_id,
    )


def test_pre_reconsent_queued_event_is_rejected_after_new_explicit_consent(sql_repo):
    anonymous_id = "queued-event-participant-123"
    subject = f"anonymous:{anonymous_id}"
    token, _, old_granted_at = sql_repo.grant_research_consent("FINPULSE-EXP-002", subject)
    queued_at = datetime.now(UTC) + timedelta(hours=12)
    assert sql_repo.withdraw_research_consent(
        experiment_id="FINPULSE-EXP-002", user_id=None, anonymous_id=anonymous_id, deletion_token=token,
    )
    sql_repo.grant_research_consent("FINPULSE-EXP-002", subject)
    stale_event = dict(
        event_id="stale-queued-event-123", name="research_task_started", occurred_at=queued_at,
        research_consent_granted_at=old_granted_at,
        anonymous_id=anonymous_id, session_id="queued-session-123", properties={}, schema_version=1, source="web",
    )
    with pytest.raises(ResearchConsentRequired):
        sql_repo.record(event=stale_event, user_id=None)
    with sql_repo._session_factory() as session:
        assert session.query(ProductEventModel).filter_by(event_id="stale-queued-event-123").one_or_none() is None


def test_assignment_without_consent_is_rejected_without_persisting_assignment(sql_repo):
    subject = "anonymous:without-consent-123"
    with pytest.raises(ResearchConsentRequired):
        sql_repo.assignment("FINPULSE-EXP-002", subject)
    subject_key = sql_repo._subject_key(subject)
    with sql_repo._session_factory() as session:
        assert session.query(ExperimentAssignmentModel).filter_by(
            experiment_id="FINPULSE-EXP-002", subject_key=subject_key,
        ).one_or_none() is None


def test_withdrawal_wins_against_a_concurrent_research_event(sql_repo):
    anonymous_id = "participant-123"
    deletion_token, _, granted_at = sql_repo.grant_research_consent("FINPULSE-EXP-002", f"anonymous:{anonymous_id}")
    event = dict(
        event_id="concurrent-event-123", name="research_task_started", occurred_at=granted_at,
        research_consent_granted_at=granted_at,
        anonymous_id=anonymous_id, session_id="session-123", properties={}, schema_version=1, source="web",
    )

    def record_event():
        try:
            return sql_repo.record(event=event, user_id=None)
        except ResearchConsentRequired:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        event_result = pool.submit(record_event)
        withdrawn_result = pool.submit(
            sql_repo.withdraw_research_consent,
            experiment_id="FINPULSE-EXP-002",
            user_id=None,
            anonymous_id=anonymous_id,
            deletion_token=deletion_token,
        )
        assert withdrawn_result.result()
        event_result.result()
    with sql_repo._session_factory() as session:
        assert session.query(ProductEventModel).filter_by(event_id="concurrent-event-123").one_or_none() is None


def test_withdrawal_and_completion_share_lock_order_and_leave_no_session(sql_repo):
    anonymous_id = "completion-race-123"
    token, _, _ = sql_repo.grant_research_consent("FINPULSE-EXP-002", f"anonymous:{anonymous_id}")
    session_id = sql_repo.start_research(
        experiment_id="FINPULSE-EXP-002", variant="control", news_slug="research-bond-v1",
        user_id=None, anonymous_id=anonymous_id,
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        completed = pool.submit(
            sql_repo.complete_research, session_id=session_id, answer_correct=True,
            usefulness_rating=4, user_id=None, anonymous_id=anonymous_id,
        )
        withdrawn = pool.submit(
            sql_repo.withdraw_research_consent, experiment_id="FINPULSE-EXP-002", user_id=None,
            anonymous_id=anonymous_id, deletion_token=token,
        )
        assert completed.result(timeout=10) in {True, False}
        assert withdrawn.result(timeout=10)
    assert sql_repo.get_research_session(session_id) is None


def test_retention_purge_removes_only_expired_research_data(sql_repo, persisted_users):
    user_id = persisted_users[0]
    anonymous_id = "participant-123"
    with sql_repo._session_factory() as session:
        old = datetime.now(UTC) - timedelta(days=91)
        session.add_all([
            ProductEventModel(
                event_id="expired-event-123", name="news_feed_viewed", occurred_at=old,
                anonymous_id=anonymous_id, session_id="session-123", properties_json="{}", schema_version=1,
                source="web", created_at=old,
            ),
            AiFeedbackModel(user_id=user_id, news_slug="test-news", useful=True, factual_error=False, created_at=old),
            ResearchSessionModel(
                id="expired-research", experiment_id="FINPULSE-EXP-002", variant="control",
                news_slug="research-bond-v1",
                anonymous_id=anonymous_id, started_at=old,
            ),
        ])
        session.commit()
    counts = sql_repo.purge_expired_research_data()
    assert counts["product_events"] == 1
    assert counts["research_sessions"] == 1
    assert counts["ai_feedback"] == 1
    with sql_repo._session_factory() as session:
        assert session.get(UserModel, user_id) is not None
        assert session.query(ProductEventModel).filter_by(event_id="expired-event-123").one_or_none() is None
        assert session.query(AiFeedbackModel).filter_by(user_id=user_id).one_or_none() is None
        assert session.get(ResearchSessionModel, "expired-research") is None


def test_retention_boundary_is_excluded_and_cleanup_is_idempotent(sql_repo, persisted_users):
    user_id = persisted_users[0]
    now = datetime.now(UTC)
    cutoff = now - timedelta(days=90)
    with sql_repo._session_factory() as session:
        session.add_all([
            ProductEventModel(
                event_id="retention-before-123", name="news_feed_viewed",
                occurred_at=cutoff - timedelta(microseconds=1), session_id="retention-session-123",
                created_at=cutoff - timedelta(microseconds=1), properties_json="{}", schema_version=1, source="web",
            ),
            ProductEventModel(
                event_id="retention-boundary-123", name="news_feed_viewed",
                occurred_at=cutoff, session_id="retention-session-123",
                created_at=cutoff, properties_json="{}", schema_version=1, source="web",
            ),
            ProductEventModel(
                event_id="retention-after-123", name="news_feed_viewed",
                occurred_at=cutoff + timedelta(microseconds=1), session_id="retention-session-123",
                created_at=cutoff + timedelta(microseconds=1), properties_json="{}", schema_version=1, source="web",
            ),
            AiFeedbackModel(
                user_id=user_id, news_slug="retention-test", useful=True, factual_error=False, created_at=cutoff,
            ),
        ])
        session.commit()

    first = sql_repo.purge_expired_research_data(now=now)
    second = sql_repo.purge_expired_research_data(now=now)
    assert first["product_events"] == 2
    assert first["ai_feedback"] == 1
    assert second["product_events"] == 0
    assert second["ai_feedback"] == 0
    with sql_repo._session_factory() as session:
        assert session.query(ProductEventModel).filter_by(event_id="retention-after-123").one_or_none()
        assert session.get(UserModel, user_id) is not None


def test_retention_cleanup_partial_database_failure_rolls_back_all_deletes(sql_repo, persisted_users):
    user_id = persisted_users[0]
    expired = datetime.now(UTC) - timedelta(days=91)
    with sql_repo._session_factory() as session:
        session.add(ProductEventModel(
            event_id="rollback-event-123", name="news_feed_viewed", occurred_at=expired,
            created_at=expired, session_id="rollback-session-123", properties_json="{}", schema_version=1,
            source="web",
        ))
        session.add(AiFeedbackModel(
            user_id=user_id, news_slug="rollback-feedback", useful=True,
            factual_error=False, created_at=expired,
        ))
        session.commit()

    bind = sql_repo._session_factory.kw["bind"]
    injected = False

    def fail_feedback_delete(connection, cursor, statement, parameters, context, executemany):
        del connection, cursor, parameters, context, executemany
        nonlocal injected
        if "DELETE" in statement.upper() and "ai_feedback" in statement:
            injected = True
            raise RuntimeError("injected cleanup failure")

    sqlalchemy_event.listen(bind, "before_cursor_execute", fail_feedback_delete)
    try:
        with pytest.raises(RuntimeError, match="injected cleanup failure"):
            sql_repo.purge_expired_research_data()
    finally:
        sqlalchemy_event.remove(bind, "before_cursor_execute", fail_feedback_delete)

    assert injected
    with sql_repo._session_factory() as session:
        assert session.query(ProductEventModel).filter_by(event_id="rollback-event-123").one_or_none()
        assert session.query(AiFeedbackModel).filter_by(user_id=user_id, news_slug="rollback-feedback").one_or_none()
        assert session.get(UserModel, user_id) is not None


def test_dashboard_excludes_legacy_experiment(sql_repo):
    for experiment in ("FINPULSE-EXP-001", "FINPULSE-EXP-002"):
        sql_repo.grant_research_consent(experiment, "anonymous:owner-123")
        sql_repo.start_research(experiment_id=experiment, variant="control", news_slug="research-bond-v1",
                                user_id=None, anonymous_id="owner-123")
    overview = sql_repo.overview(7)
    assert overview["research_started"] == 1
    assert sum(row["started"] for row in overview["experiment_variants"]) == 1


@pytest.mark.slow
@pytest.mark.parametrize("count", [3000, 30000, 99999])
def test_dashboard_synthetic_profile(sql_repo, count):
    if os.environ.get("FINPULSE_RUN_PROFILE") != "1":
        pytest.skip("opt-in diagnostic profile")
    now = datetime.now(UTC) - timedelta(minutes=5)
    names = ["news_feed_viewed", "ai_analysis_viewed", "source_link_clicked"]
    with sql_repo._session_factory() as session:
        for start in range(0, count, 3000):
            session.bulk_insert_mappings(ProductEventModel, [dict(
                event_id=f"synthetic-{i}", name=names[i % 3],
                occurred_at=now + timedelta(seconds=i % 3),
                anonymous_id=f"synthetic-{i // 3}", session_id=f"session-{i // 3}",
                properties_json='{"fixture":"synthetic"}', schema_version=1, source="web",
            ) for i in range(start, min(start + 3000, count))])
        session.commit()
    durations = []
    peaks = []
    for _ in range(3):
        tracemalloc.start()
        started = time.perf_counter()
        result = sql_repo.overview(7)
        durations.append(time.perf_counter() - started)
        peaks.append(tracemalloc.get_traced_memory()[1] / 1024 / 1024)
        tracemalloc.stop()
        assert result["active_users"] == count // 3
        assert result["activated_users"] == count // 3
        assert [step["users"] for step in result["funnel"]] == [count // 3] * 3
    print(f"events={count} seconds={durations} peak_python_mib={peaks}")
