from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.application.use_cases.public_news.public_news import GetPublicNewsFeed
from app.application.use_cases.summarize_article import GetNewsFeed
from app.core.settings import settings
from app.infrastructure.news.rss_service import RssNewsItem


def _item(index: int) -> RssNewsItem:
    return RssNewsItem(
        title=f"Новость рынка {index}", url=f"https://example.test/{index}", source="Источник",
        category="macro", market="RU", summary="Анонс новости финансового рынка с данными.",
        published_at=datetime.now(timezone.utc), slug=f"news-{index}",
    )


class _Repo:
    def __init__(self):
        self.saved = []

    def upsert_by_url(self, **kwargs):
        self.saved.append(kwargs)


class _Rss:
    def __init__(self, items):
        self.items = items

    def fetch_latest(self, limit):
        assert limit == 40
        return self.items


class _Generator:
    def __init__(self, *, rejected=0, malformed=False, unavailable=False):
        self.calls = 0
        self.flags = []
        self.rejected = rejected
        self.malformed = malformed
        self.unavailable = unavailable

    @property
    def logical_model_calls(self):
        return self.calls

    @property
    def llm(self):
        return SimpleNamespace(chat_http_attempts=self.calls)

    def build_public_rss_payload(self, item, *, use_llm=True):
        self.flags.append(use_llm)
        if use_llm:
            self.calls += 1
            if self.unavailable:
                payload = {"_source_type": "rss+rules", "summary": "rules fallback"}
            elif self.malformed:
                payload = {"_source_type": "rss+rules", "summary": "rules fallback"}
            else:
                payload = _worthy_payload()
        else:
            payload = _worthy_payload()
        if self.calls and self.calls <= self.rejected:
            payload = {"quality": {"is_public_feed_worthy": False}}
        return payload

    def execute(self, *args, **kwargs):
        self.fallback_kwargs = kwargs


def _worthy_payload():
    return {
        "summary": "Подробное сообщение содержит подтвержденные сведения о финансовом рынке.",
        "facts": [
            "Регулятор сообщил решение по ключевой ставке в опубликованном официальном сообщении.",
            "В сообщении приведены данные о денежно-кредитных условиях в российской экономике.",
        ],
        "indicator": {"confidence": "high", "importance": "high"},
    }


def _case(monkeypatch, items, *, limit=3, rejected=0, malformed=False, unavailable=False):
    monkeypatch.setattr(settings, "NEWS_PUBLIC_RSS_LLM_LIMIT", limit)
    monkeypatch.setattr(settings, "NEWS_USE_LLM", True)
    monkeypatch.setattr(settings, "NEWS_LLM_FOR_PUBLIC_RSS", True)
    generator = _Generator(rejected=rejected, malformed=malformed, unavailable=unavailable)
    repo = _Repo()
    feed = GetPublicNewsFeed(repo, _Rss(items), generator)
    viewed, accepted, logical_calls = feed._refresh_from_rss(limit=40, llm_budget=limit)
    return feed, repo, generator, viewed, accepted, logical_calls


def test_call_budget_is_independent_from_accepted_count_when_all_40_rejected(monkeypatch):
    _, _, generator, viewed, accepted, logical_calls = _case(
        monkeypatch, [_item(i) for i in range(40)], rejected=40
    )

    assert viewed == 40
    assert accepted == 0
    assert generator.calls == logical_calls == 3
    assert sum(generator.flags) == 3


def test_partially_rejected_rss_still_uses_only_configured_budget(monkeypatch):
    _, _, generator, viewed, accepted, logical_calls = _case(
        monkeypatch, [_item(i) for i in range(10)], rejected=2
    )

    assert viewed == 10
    assert accepted == 8
    assert generator.calls == logical_calls == 3


def test_all_accepted_news_still_obey_budget(monkeypatch):
    _, _, generator, viewed, accepted, logical_calls = _case(monkeypatch, [_item(i) for i in range(40)])

    assert viewed == 40
    assert accepted == 40
    assert generator.calls == logical_calls == 3


@pytest.mark.parametrize("failure", ["malformed", "unavailable"])
def test_bad_model_responses_keep_rules_fallback_without_extra_calls(monkeypatch, failure):
    _, _, generator, viewed, accepted, logical_calls = _case(
        monkeypatch, [_item(i) for i in range(8)], **{failure: True}
    )

    assert accepted == 8
    assert viewed == 8
    assert generator.calls == logical_calls == 3
    assert generator.flags == [True, True, True] + [False] * 5


def test_zero_limit_disables_all_rss_model_calls(monkeypatch):
    _, _, generator, viewed, accepted, logical_calls = _case(
        monkeypatch, [_item(i) for i in range(40)], limit=0
    )

    assert viewed == 40
    assert accepted == 40
    assert generator.calls == logical_calls == 0
    assert not any(generator.flags)


def test_refresh_returns_separate_observed_counters(monkeypatch):
    feed, _, generator, _, _, _ = _case(monkeypatch, [_item(i) for i in range(40)], limit=2, rejected=40)

    stats = feed._refresh_public(force=True)

    assert stats.rss_items_viewed == 40
    assert stats.accepted_cards == 0
    assert stats.logical_model_calls == 2
    assert stats.http_attempts == 2
    assert generator.fallback_kwargs["llm_call_budget"] == 0


def test_reaching_limit_disables_remaining_calls(monkeypatch):
    _, _, generator, viewed, _, logical_calls = _case(
        monkeypatch, [_item(i) for i in range(40)], limit=2
    )

    assert viewed == 40
    assert generator.calls == logical_calls == 2
    assert generator.flags == [True, True] + [False] * 38


def test_empty_rss_reserves_remaining_budget_for_at_most_two_overview_calls(monkeypatch):
    feed, _, generator, viewed, accepted, rss_calls = _case(monkeypatch, [], limit=2)
    feed._refresh_public(force=True)

    assert viewed == accepted == rss_calls == generator.calls == 0
    assert generator.fallback_kwargs["llm_call_budget"] == 2


def test_public_overview_fallback_consumes_shared_budget_sequentially(monkeypatch):
    monkeypatch.setattr(settings, "NEWS_USE_LLM", True)
    use_case = GetNewsFeed(
        scraper=SimpleNamespace(fetch_article_text=lambda url: "Подробный источник с финансовой информацией."),
        llm=SimpleNamespace(chat=lambda prompt: "{}"),
        cache_repo=SimpleNamespace(get=lambda **kwargs: None, upsert=lambda **kwargs: None),
        news_repo=SimpleNamespace(upsert_by_url=lambda **kwargs: None), rss=None,
    )
    use_case._pick_sources = lambda **kwargs: [
        ("RU", "macro", "https://example.test/1"),
        ("RU", "stocks", "https://example.test/2"),
    ]
    prompts = []
    use_case.llm.chat = lambda prompt: prompts.append(prompt) or "{}"
    use_case._make_base_prompt = lambda **kwargs: "prompt"
    use_case._get_or_build_base = None
    # Exercise the actual sequential source loop with the normal method restored.
    use_case._get_or_build_base = GetNewsFeed._get_or_build_base.__get__(use_case, GetNewsFeed)
    use_case.execute(SimpleNamespace(id=0), audience="public", llm_call_budget=1)

    assert prompts == ["prompt"]


def test_rss_consumption_leaves_no_fallback_budget(monkeypatch):
    feed, _, generator, viewed, accepted, rss_calls = _case(
        monkeypatch, [_item(i) for i in range(3)], limit=2
    )
    # Force the fallback path to verify leftover budget is explicitly passed.
    monkeypatch.setattr(feed, "_refresh_from_rss", lambda limit, *, llm_budget: (0, 0, 2))
    feed._refresh_public(force=True)

    assert viewed == accepted == 3
    assert rss_calls == generator.calls == 2
    assert generator.fallback_kwargs["llm_call_budget"] == 0
