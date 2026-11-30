import pytest

from app.application.services.research_tasks import TASK_ID, score, task_options


def test_coupon_answer_is_60_and_other_options_are_incorrect():
    for option in task_options("session-a"):
        assert score("session-a", TASK_ID, option["id"]) == (option["label"] == "60 рублей")


def test_options_are_stable_within_session_but_ids_differ_between_sessions():
    assert task_options("session-a") == task_options("session-a")
    assert {o["id"] for o in task_options("session-a")}.isdisjoint(o["id"] for o in task_options("session-b"))


def test_foreign_option_and_unsupported_version_are_rejected():
    with pytest.raises(ValueError):
        score("session-a", TASK_ID, task_options("session-b")[0]["id"])
    with pytest.raises(ValueError):
        score("session-a", "unknown-version", "option")
