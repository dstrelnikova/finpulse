from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.infrastructure.database.analytics_repo_impl import AnalyticsRepositorySQL


def event(name: str, minutes: int, user_id: int = 1):
    return SimpleNamespace(
        name=name,
        occurred_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=minutes),
        user_id=user_id,
        anonymous_id="anonymous-1",
    )


def test_ordered_funnel_does_not_count_action_before_analysis():
    result = AnalyticsRepositorySQL._ordered_funnel(
        [event("news_feed_viewed", 1), event("feedback_submitted", 2), event("ai_analysis_viewed", 3)],
        [
            ("News feed", {"news_feed_viewed"}),
            ("AI analysis", {"ai_analysis_viewed"}),
            ("Meaningful", {"feedback_submitted"}),
        ],
    )

    assert [step["users"] for step in result] == [1, 1, 0]


def test_ordered_funnel_counts_following_meaningful_action():
    result = AnalyticsRepositorySQL._ordered_funnel(
        [event("news_feed_viewed", 1), event("ai_analysis_viewed", 2), event("source_link_clicked", 3)],
        [
            ("News feed", {"news_feed_viewed"}),
            ("AI analysis", {"ai_analysis_viewed"}),
            ("Meaningful", {"source_link_clicked", "feedback_submitted"}),
        ],
    )

    assert [step["users"] for step in result] == [1, 1, 1]


STEPS = [("Feed", {"feed"}), ("Analysis", {"analysis"}), ("Value", {"value"})]


def test_missing_first_stage_cannot_enter_later_stages():
    result = AnalyticsRepositorySQL._ordered_funnel([event("analysis", 2), event("value", 3)], STEPS)
    assert [step["users"] for step in result] == [0, 0, 0]


def test_missing_middle_stage_cannot_reenter_funnel():
    result = AnalyticsRepositorySQL._ordered_funnel([event("feed", 1), event("value", 3)], STEPS)
    assert [step["users"] for step in result] == [1, 0, 0]


def test_users_cannot_share_stages():
    result = AnalyticsRepositorySQL._ordered_funnel(
        [event("feed", 1, 1), event("analysis", 2, 2), event("value", 3, 2)], STEPS
    )
    assert [step["users"] for step in result] == [1, 0, 0]


def test_repeated_unsorted_events_count_each_user_once():
    result = AnalyticsRepositorySQL._ordered_funnel(
        [event("value", 4), event("analysis", 3), event("feed", 2), event("feed", 1), event("value", 5)],
        STEPS,
    )
    assert [step["users"] for step in result] == [1, 1, 1]
    assert [step["conversion_from_previous"] for step in result] == [None, 1.0, 1.0]


def test_empty_funnel_has_no_conversions():
    result = AnalyticsRepositorySQL._ordered_funnel([], STEPS)
    assert [step["users"] for step in result] == [0, 0, 0]
    assert all(step["conversion_from_previous"] is None for step in result)
