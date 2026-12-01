from app.core.settings import settings
from app.infrastructure.llm.gigachat_llm_service import GigaChatLLMService


class _Response:
    def __init__(self, payload: dict, status_code: int = 200, text: str = "", headers=None):
        self._payload = payload
        self.status_code = status_code
        self.text = text
        self.headers = headers or {}

    def json(self):
        return self._payload


def test_gigachat_service_gets_token_and_sends_chat(monkeypatch):
    monkeypatch.setattr(settings, "GIGACHAT_AUTH_KEY", "test-auth-key")
    monkeypatch.setattr(settings, "GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
    monkeypatch.setattr(settings, "GIGACHAT_MODEL", "GigaChat")
    monkeypatch.setattr(settings, "GIGACHAT_OAUTH_URL", "https://oauth.example.test")
    monkeypatch.setattr(settings, "GIGACHAT_API_URL", "https://api.example.test/v1")
    monkeypatch.setattr(settings, "GIGACHAT_VERIFY_SSL", True)

    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        if url == "https://oauth.example.test":
            return _Response({"access_token": "token", "expires_at": 4_102_444_800})
        return _Response({"choices": [{"message": {"content": "{\"ok\": true}"}}]})

    monkeypatch.setattr("app.infrastructure.llm.gigachat_llm_service.requests.post", fake_post)

    service = GigaChatLLMService()

    assert service.chat("ping") == "{\"ok\": true}"
    assert calls[0][1]["headers"]["Authorization"] == "Basic test-auth-key"
    assert calls[0][1]["verify"] is True
    assert calls[0][1]["data"] == {"scope": "GIGACHAT_API_PERS"}
    assert calls[1][0] == "https://api.example.test/v1/chat/completions"
    assert calls[1][1]["headers"]["Authorization"] == "Bearer token"
    assert calls[1][1]["verify"] is True
    assert calls[1][1]["json"]["model"] == "GigaChat"


def test_gigachat_429_retries_are_bounded_by_configured_attempt_count(monkeypatch):
    monkeypatch.setattr(settings, "GIGACHAT_AUTH_KEY", "test-auth-key")
    monkeypatch.setattr(settings, "GIGACHAT_OAUTH_URL", "https://oauth.example.test")
    monkeypatch.setattr(settings, "GIGACHAT_API_URL", "https://api.example.test/v1")
    monkeypatch.setattr(settings, "GIGACHAT_MAX_RETRIES", 2)
    monkeypatch.setattr(settings, "GIGACHAT_MIN_REQUEST_INTERVAL_SEC", 0)
    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        if "oauth" in url:
            return _Response({"access_token": "token", "expires_at": 4_102_444_800})
        if len([call for call in calls if "chat/completions" in call]) < 3:
            return _Response({}, status_code=429, headers={"Retry-After": "1"})
        return _Response({"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr("app.infrastructure.llm.gigachat_llm_service.requests.post", fake_post)
    monkeypatch.setattr("app.infrastructure.llm.gigachat_llm_service.time.sleep", lambda _: None)

    service = GigaChatLLMService()
    assert service.chat("ping") == "ok"
    assert sum("chat/completions" in call for call in calls) == 3
    assert service.chat_http_attempts == 3


def test_gigachat_does_not_exceed_max_retries_when_rate_limited(monkeypatch):
    monkeypatch.setattr(settings, "GIGACHAT_AUTH_KEY", "test-auth-key")
    monkeypatch.setattr(settings, "GIGACHAT_OAUTH_URL", "https://oauth.example.test")
    monkeypatch.setattr(settings, "GIGACHAT_API_URL", "https://api.example.test/v1")
    monkeypatch.setattr(settings, "GIGACHAT_MAX_RETRIES", 1)
    monkeypatch.setattr(settings, "GIGACHAT_MIN_REQUEST_INTERVAL_SEC", 0)
    chat_calls = []

    def fake_post(url, **kwargs):
        if "oauth" in url:
            return _Response({"access_token": "token", "expires_at": 4_102_444_800})
        chat_calls.append(url)
        return _Response({}, status_code=429)

    monkeypatch.setattr("app.infrastructure.llm.gigachat_llm_service.requests.post", fake_post)
    monkeypatch.setattr("app.infrastructure.llm.gigachat_llm_service.time.sleep", lambda _: None)

    try:
        service = GigaChatLLMService()
        service.chat("ping")
    except RuntimeError as exc:
        assert "HTTP 429" in str(exc)
    else:
        raise AssertionError("Expected bounded retry exhaustion")

    assert len(chat_calls) == 2
    assert service.chat_http_attempts == 2
