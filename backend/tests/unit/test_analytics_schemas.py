from pydantic import ValidationError
import pytest

from app.presentation.schemas.analytics import AiFeedbackIn, ResearchCompleteIn, ResearchStartIn


def test_feedback_accepts_existing_cyrillic_news_slug():
    payload = AiFeedbackIn(
        news_slug="аэрофлот-завершил-i-квартал-333e674c",
        useful=True,
        factual_error=False,
    )

    assert payload.news_slug.startswith("аэрофлот")


@pytest.mark.parametrize("slug", ["", "has space", "path/segment", "path\\segment"])
def test_feedback_rejects_unsafe_slug(slug: str):
    with pytest.raises(ValidationError):
        AiFeedbackIn(news_slug=slug, useful=True)


def test_research_completion_accepts_option_id_without_accepting_answer_text():
    payload = ResearchCompleteIn(
        answer_option="supported_fact",
        usefulness_rating=5,
        anonymous_id="anonymous-user-123",
    )

    assert payload.anonymous_id == "anonymous-user-123"
    assert payload.answer_option == "supported_fact"


def test_research_start_accepts_cyrillic_slug():
    payload = ResearchStartIn(news_slug="заявление-банка-россии-24-апреля-2026", anonymous_id="anonymous-user-123")

    assert payload.news_slug.startswith("заявление")
