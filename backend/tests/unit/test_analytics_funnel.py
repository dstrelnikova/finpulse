from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.infrastructure.database.analytics_repo_impl import AnalyticsRepositorySQL


def event(name: str, minutes: int):
    return SimpleNamespace(
        name=name,
        occurred_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=minutes),
        user_id=1,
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
