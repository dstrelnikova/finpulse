from datetime import UTC, datetime, timedelta

import pytest


def event_payload(occurred_at: datetime) -> dict:
    return {
        "event_id": "event-id-12345678",
        "name": "news_feed_viewed",
        "occurred_at": occurred_at.isoformat(),
        "anonymous_id": "anonymous-user-123",
        "session_id": "session-user-123",
        "properties": {"source": "test"},
        "schema_version": 1,
        "source": "web",
    }


@pytest.mark.integration
def test_analytics_event_accepts_recent_timestamp_and_rejects_stale_data(client, fake_analytics_repo):
    accepted = client.post("/analytics/events", json=event_payload(datetime.now(UTC)))
    stale = client.post("/analytics/events", json=event_payload(datetime.now(UTC) - timedelta(days=8)))

    assert accepted.status_code == 202
    assert accepted.json() == {"accepted": True, "duplicate": False}
    assert stale.status_code == 422
    assert len(fake_analytics_repo.events) == 1


@pytest.mark.integration
def test_product_analytics_overview_requires_dedicated_permission(client, auth_headers_for):
    anonymous = client.get("/admin/product-analytics/overview")
    regular = client.get("/admin/product-analytics/overview", headers=auth_headers_for("user@example.com"))
    admin = client.get("/admin/product-analytics/overview", headers=auth_headers_for("admin@example.com"))

    assert anonymous.status_code == 401
    assert regular.status_code == 403
    assert admin.status_code == 200


@pytest.mark.integration
def test_research_completion_is_scored_server_side_and_does_not_forward_answer(client, fake_analytics_repo):
    response = client.post(
        "/research/ai-summary/research-session-1/complete",
        json={
            "answer_option": "supported_fact",
            "usefulness_rating": 5,
            "anonymous_id": "anonymous-user-123",
        },
    )

    assert response.status_code == 200
    assert response.json() == {"saved": True}
    assert fake_analytics_repo.completed is not None
    assert fake_analytics_repo.completed["answer_correct"] is True
    assert "answer" not in fake_analytics_repo.completed
    assert "answer_option" not in fake_analytics_repo.completed
