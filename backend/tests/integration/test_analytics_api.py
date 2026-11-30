from datetime import UTC, datetime, timedelta

import pytest
from app.application.services.research_tasks import task_options


def event_payload(occurred_at: datetime) -> dict:
    return {
        "event_id": "event-id-12345678",
        "name": "news_feed_viewed",
        "occurred_at": occurred_at.isoformat(),
        "anonymous_id": "anonymous-user-123",
        "session_id": "session-user-123",
        "properties": {"source": "public_feed"},
        "schema_version": 1,
        "source": "web",
    }


def grant_consent(client, anonymous_id: str = "anonymous-user-123") -> tuple[str, datetime]:
    response = client.post("/research/ai-summary/consent", json={"anonymous_id": anonymous_id})
    assert response.status_code == 200
    return response.json()["deletion_token"], datetime.fromisoformat(response.json()["granted_at"])


@pytest.mark.integration
def test_analytics_event_accepts_recent_timestamp_and_rejects_stale_data(client, fake_analytics_repo):
    accepted = client.post("/analytics/events", json=event_payload(datetime.now(UTC)))
    stale = client.post("/analytics/events", json=event_payload(datetime.now(UTC) - timedelta(days=8)))

    assert accepted.status_code == 202
    assert accepted.json() == {"accepted": True, "duplicate": False}
    assert stale.status_code == 422
    assert len(fake_analytics_repo.events) == 1


@pytest.mark.integration
def test_analytics_event_rejects_unallowlisted_or_sensitive_properties(client, fake_analytics_repo):
    payload = event_payload(datetime.now(UTC))
    payload["properties"] = {"auth_token": "must-not-be-stored"}

    response = client.post("/analytics/events", json=payload)

    assert response.status_code == 422
    assert fake_analytics_repo.events == []


@pytest.mark.integration
def test_analytics_rejects_retired_session_started_event(client, fake_analytics_repo):
    payload = event_payload(datetime.now(UTC))
    payload["name"] = "session_started"
    payload["properties"] = {}

    response = client.post("/analytics/events", json=payload)

    assert response.status_code == 422
    assert fake_analytics_repo.events == []


@pytest.mark.integration
def test_product_analytics_overview_requires_dedicated_permission(client, auth_headers_for):
    anonymous = client.get("/admin/product-analytics/overview")
    regular = client.get("/admin/product-analytics/overview", headers=auth_headers_for("user@example.com"))
    admin = client.get("/admin/product-analytics/overview", headers=auth_headers_for("admin@example.com"))

    assert anonymous.status_code == 401
    assert regular.status_code == 403
    assert admin.status_code == 200


@pytest.mark.integration
def test_ai_feedback_deletion_is_authenticated_and_scoped_to_current_user(
    client, auth_headers_for, fake_analytics_repo,
):
    fake_analytics_repo.feedback[(1, "market-brief")] = {"useful": True}
    fake_analytics_repo.feedback[(2, "market-brief")] = {"useful": False}

    assert client.delete("/ai-feedback/market-brief").status_code == 401
    deleted = client.delete("/ai-feedback/market-brief", headers=auth_headers_for("user@example.com"))

    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert (1, "market-brief") not in fake_analytics_repo.feedback
    assert fake_analytics_repo.feedback[(2, "market-brief")] == {"useful": False}
    assert client.delete("/ai-feedback/market-brief", headers=auth_headers_for("user@example.com")).status_code == 404


@pytest.mark.integration
def test_research_completion_is_scored_server_side_and_does_not_forward_answer(client, fake_analytics_repo):
    _, granted_at = grant_consent(client)
    response = client.post(
        "/research/ai-summary/research-session-1/complete",
        json={
            "answer_option": next(o["id"] for o in task_options("research-session-1") if o["label"] == "60 рублей"),
            "usefulness_rating": 5,
            "anonymous_id": "anonymous-user-123",
            "research_consent_granted_at": granted_at.isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json() == {"saved": True}
    assert fake_analytics_repo.completed is not None
    assert fake_analytics_repo.completed["answer_correct"] is True
    assert "answer" not in fake_analytics_repo.completed
    assert "answer_option" not in fake_analytics_repo.completed


def test_research_start_returns_versioned_material_without_live_news(client):
    grant_consent(client, "participant-123")
    response = client.post("/research/ai-summary/start", json={
        "news_slug": "research-bond-v1", "anonymous_id": "participant-123",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["task_id"] == "research-bond-v1"
    assert "1000" in data["material"]
    assert len(data["options"]) == 3
    assert data["analysis"]


@pytest.mark.integration
def test_research_uses_browser_pseudonymous_id_even_when_authenticated(
    client, auth_headers_for, fake_analytics_repo,
):
    participant_id = "browser-research-123"
    grant_consent(client, participant_id)
    response = client.post(
        "/research/ai-summary/start",
        headers=auth_headers_for("user@example.com"),
        json={"news_slug": "research-bond-v1", "anonymous_id": participant_id},
    )
    assert response.status_code == 201
    assert fake_analytics_repo.assignments == {f"anonymous:{participant_id}"}
    assert fake_analytics_repo.started_research[0]["user_id"] is None


def test_research_rejects_unknown_task_and_foreign_option(client, fake_analytics_repo):
    grant_consent(client, "participant-123")
    assert client.post("/research/ai-summary/start", json={
        "news_slug": "unknown-task", "anonymous_id": "participant-123",
    }).status_code == 404
    response = client.post("/research/ai-summary/research-session-1/complete", json={
        "answer_option": "supported_fact", "usefulness_rating": 4, "anonymous_id": "participant-123",
    })
    assert response.status_code == 422
    assert fake_analytics_repo.completed is None


def test_research_requires_consent_and_withdrawal_deletes_research_data(client, fake_analytics_repo):
    started_without_consent = client.post("/research/ai-summary/start", json={
        "news_slug": "research-bond-v1", "anonymous_id": "participant-123",
    })
    assert started_without_consent.status_code == 409
    assert fake_analytics_repo.assignments == set()

    deletion_token, granted_at = grant_consent(client, "participant-123")
    event = event_payload(datetime.now(UTC))
    event.update(
        {
            "name": "research_task_started",
            "anonymous_id": "participant-123",
            "research_consent_granted_at": granted_at.isoformat(),
            "properties": {"variant": "control", "task_id": "research-bond-v1"},
        }
    )
    assert client.post("/analytics/events", json=event).status_code == 202
    withdrawn = client.post("/research/ai-summary/withdraw", json={
        "anonymous_id": "participant-123", "deletion_token": deletion_token,
    })
    assert withdrawn.status_code == 200
    assert withdrawn.json() == {"deleted": True}
    assert fake_analytics_repo.events == []
    assert client.post("/analytics/events", json={**event, "event_id": "event-id-99999999"}).status_code == 409


@pytest.mark.integration
def test_queued_research_event_from_before_reconsent_is_rejected(client, fake_analytics_repo):
    old_token, old_granted_at = grant_consent(client, "participant-queued-123")
    old_timestamp = datetime.now(UTC) + timedelta(hours=12)
    assert client.post("/research/ai-summary/withdraw", json={
        "anonymous_id": "participant-queued-123", "deletion_token": old_token,
    }).status_code == 200
    grant_consent(client, "participant-queued-123")
    payload = event_payload(old_timestamp)
    payload.update({
        "name": "research_task_started", "anonymous_id": "participant-queued-123",
        "research_consent_granted_at": old_granted_at.isoformat(),
        "properties": {"variant": "control", "task_id": "research-bond-v1"},
    })
    response = client.post("/analytics/events", json=payload)
    assert response.status_code == 409
    assert fake_analytics_repo.events == []


@pytest.mark.integration
def test_research_event_requires_current_consent_epoch(client, fake_analytics_repo):
    grant_consent(client, "epoch-required-123")
    payload = event_payload(datetime.now(UTC))
    payload.update({
        "name": "research_task_started", "anonymous_id": "epoch-required-123",
        "properties": {"variant": "control", "task_id": "research-bond-v1"},
    })

    response = client.post("/analytics/events", json=payload)

    assert response.status_code == 422
    assert fake_analytics_repo.events == []
