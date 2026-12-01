import pytest

from app.application.use_cases.chat.chat_with_llm import ChatModelUnavailable, ChatWithLLM
from app.infrastructure.dependencies import get_chat_use_case


class UnavailableChatUseCase:
    async def execute_async(self, **kwargs):
        del kwargs
        raise ChatModelUnavailable()


class EchoChatUseCase:
    async def execute_async(self, **kwargs):
        return kwargs["user_message"]


class SuccessfulLLM:
    async def chat_async(self, **kwargs):
        del kwargs
        return "Облигация — это долг эмитента перед инвестором с условиями возврата денег."


class FailingLLM:
    async def chat_async(self, **kwargs):
        del kwargs
        raise RuntimeError("model unavailable")


@pytest.mark.integration
def test_chat_safe_mode_returns_supported_definition_without_calling_model(
    client, test_app, auth_headers_for, fake_chat_message_repo, monkeypatch,
):
    monkeypatch.setattr("app.core.settings.settings.CHAT_SAFE_MODE", True)
    use_case = ChatWithLLM(llm=FailingLLM(), chat_repo=fake_chat_message_repo)
    test_app.dependency_overrides[get_chat_use_case] = lambda: use_case
    headers = auth_headers_for("user@example.com")
    try:
        response = client.post(
            "/chat/send",
            headers=headers,
            json={"message": "Что такое облигация?"},
        )
        history = client.get("/chat/history", headers=headers)
    finally:
        test_app.dependency_overrides.pop(get_chat_use_case, None)

    assert response.status_code == 200
    assert "долговая ценная бумага" in response.json()["answer"]
    assert "без генерации модели" in response.json()["answer"]
    assert [(row["role"], row["content"]) for row in history.json()] == [
        ("user", "Что такое облигация?"),
        ("FinPulse", response.json()["answer"]),
    ]


@pytest.mark.integration
def test_chat_returns_503_when_model_is_unavailable(client, test_app, auth_headers_for):
    test_app.dependency_overrides[get_chat_use_case] = lambda: UnavailableChatUseCase()
    try:
        response = client.post(
            "/chat/send",
            headers=auth_headers_for("user@example.com"),
            json={"message": "Что такое облигация?"},
        )
    finally:
        test_app.dependency_overrides.pop(get_chat_use_case, None)

    assert response.status_code == 503
    assert response.json()["detail"] == "CHAT_MODEL_UNAVAILABLE"


@pytest.mark.integration
@pytest.mark.parametrize("message", ["", "x" * 4001])
def test_chat_rejects_message_outside_allowed_length(client, auth_headers_for, message):
    response = client.post(
        "/chat/send",
        headers=auth_headers_for("user@example.com"),
        json={"message": message},
    )

    assert response.status_code == 422


@pytest.mark.integration
def test_chat_accepts_message_at_max_length(client, test_app, auth_headers_for):
    test_app.dependency_overrides[get_chat_use_case] = lambda: EchoChatUseCase()
    try:
        response = client.post(
            "/chat/send",
            headers=auth_headers_for("user@example.com"),
            json={"message": "x" * 4000},
        )
    finally:
        test_app.dependency_overrides.pop(get_chat_use_case, None)

    assert response.status_code == 200
    assert response.json()["answer"] == "x" * 4000


@pytest.mark.integration
def test_chat_saves_history_and_isolates_users(
    client,
    test_app,
    auth_headers_for,
    fake_chat_message_repo,
    monkeypatch,
):
    monkeypatch.setattr("app.core.settings.settings.CHAT_SAFE_MODE", False)
    use_case = ChatWithLLM(llm=SuccessfulLLM(), chat_repo=fake_chat_message_repo)
    test_app.dependency_overrides[get_chat_use_case] = lambda: use_case
    try:
        sent = client.post(
            "/chat/send",
            headers=auth_headers_for("user@example.com"),
            json={"message": "Что такое облигация?"},
        )
        user_history = client.get(
            "/chat/history",
            headers=auth_headers_for("user@example.com"),
        )
        other_history = client.get(
            "/chat/history",
            headers=auth_headers_for("pro@example.com"),
        )
    finally:
        test_app.dependency_overrides.pop(get_chat_use_case, None)

    assert sent.status_code == 200
    assert user_history.status_code == 200
    assert [(item["role"], item["content"]) for item in user_history.json()] == [
        ("user", "Что такое облигация?"),
        ("FinPulse", "Облигация — это долг эмитента перед инвестором с условиями возврата денег."),
    ]
    assert other_history.status_code == 200
    assert other_history.json() == []


@pytest.mark.integration
def test_chat_failure_persists_only_user_message_and_manual_retry_is_a_new_message(
    client, test_app, auth_headers_for, fake_chat_message_repo, monkeypatch,
):
    monkeypatch.setattr("app.core.settings.settings.CHAT_SAFE_MODE", False)
    use_case = ChatWithLLM(llm=FailingLLM(), chat_repo=fake_chat_message_repo)
    test_app.dependency_overrides[get_chat_use_case] = lambda: use_case
    try:
        headers = auth_headers_for("user@example.com")
        first = client.post("/chat/send", headers=headers, json={"message": "Объясни купон"})
        retry = client.post("/chat/send", headers=headers, json={"message": "Объясни купон"})
        history = client.get("/chat/history", headers=headers)
    finally:
        test_app.dependency_overrides.pop(get_chat_use_case, None)

    assert first.status_code == retry.status_code == 503
    assert [item["role"] for item in history.json()] == ["user", "user"]
    assert [item["content"] for item in history.json()] == ["Объясни купон", "Объясни купон"]
