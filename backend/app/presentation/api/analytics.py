from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.infrastructure.database.analytics_repo_impl import AnalyticsRepositorySQL
from app.infrastructure.database.news_repo_impl import NewsRepositorySQL
from app.infrastructure.dependencies import get_analytics_repo, get_news_repo
from app.infrastructure.security.auth_jwt import decode_token
from app.infrastructure.security.auth_jwt import get_current_user
from app.infrastructure.security.authz import require_permissions
from app.application.services.experiment_statistics import continuous_sample_size, proportion_sample_size
from app.presentation.schemas.analytics import (
    AnalyticsOverviewOut,
    AiFeedbackIn,
    AiFeedbackOut,
    ProductEventIn,
    ResearchCompleteIn,
    ResearchCompleteOut,
    ResearchStartIn,
    ResearchStartOut,
    SampleSizeIn,
    SampleSizeOut,
    TrackEventOut,
)

router = APIRouter(tags=["Product Analytics"])
security = HTTPBearer(auto_error=False)
EXPERIMENT_ID = "FINPULSE-EXP-001"


def optional_user_id(credentials: HTTPAuthorizationCredentials | None = Depends(security)) -> int | None:
    if not credentials:
        return None
    try:
        payload = decode_token(credentials.credentials)
        return int(payload.get("sub")) if payload.get("type") == "access" else None
    except Exception:
        return None


@router.post("/analytics/events", response_model=TrackEventOut, status_code=202)
def track_event(
    payload: ProductEventIn,
    user_id: int | None = Depends(optional_user_id),
    repo: AnalyticsRepositorySQL = Depends(get_analytics_repo),
):
    now = datetime.now(UTC)
    if (
        payload.occurred_at.tzinfo is None
        or payload.occurred_at > now + timedelta(days=1)
        or payload.occurred_at < now - timedelta(days=7)
    ):
        raise HTTPException(status_code=422, detail="invalid event timestamp")
    accepted = repo.record(event=payload.model_dump(), user_id=user_id)
    return {"accepted": accepted, "duplicate": not accepted}


@router.post(
    "/research/ai-summary/start",
    response_model=ResearchStartOut,
    status_code=201,
)
def start_research(
    payload: ResearchStartIn,
    user_id: int | None = Depends(optional_user_id),
    repo: AnalyticsRepositorySQL = Depends(get_analytics_repo),
    news_repo: NewsRepositorySQL = Depends(get_news_repo),
):
    if not user_id and not payload.anonymous_id:
        raise HTTPException(status_code=422, detail="anonymous_id is required for anonymous research")
    if not news_repo.get_public_by_slug(payload.news_slug):
        raise HTTPException(status_code=404, detail="news item not found")
    subject = f"user:{user_id}" if user_id else f"anonymous:{payload.anonymous_id}"
    variant = repo.assignment(EXPERIMENT_ID, subject)
    session_id = repo.start_research(
        experiment_id=EXPERIMENT_ID,
        variant=variant,
        news_slug=payload.news_slug,
        user_id=user_id,
        anonymous_id=payload.anonymous_id,
    )
    return {"experiment_id": EXPERIMENT_ID, "variant": variant, "session_id": session_id}


@router.post("/research/ai-summary/{session_id}/complete", response_model=ResearchCompleteOut)
def complete_research(
    session_id: str,
    payload: ResearchCompleteIn,
    user_id: int | None = Depends(optional_user_id),
    repo: AnalyticsRepositorySQL = Depends(get_analytics_repo),
    news_repo: NewsRepositorySQL = Depends(get_news_repo),
):
    session = repo.get_research_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="research session not found")
    if not news_repo.get_public_by_slug(session.news_slug):
        raise HTTPException(status_code=404, detail="news item not found")
    return {
        "saved": repo.complete_research(
            session_id=session_id,
            answer_correct=payload.answer_option == "supported_fact",
            usefulness_rating=payload.usefulness_rating,
            user_id=user_id,
            anonymous_id=payload.anonymous_id,
        )
    }


@router.put(
    "/ai-feedback",
    response_model=AiFeedbackOut,
    dependencies=[Depends(require_permissions(["news:read"]))],
)
def save_ai_feedback(
    payload: AiFeedbackIn,
    current_user=Depends(get_current_user),
    repo: AnalyticsRepositorySQL = Depends(get_analytics_repo),
    news_repo: NewsRepositorySQL = Depends(get_news_repo),
):
    if not news_repo.get_public_by_slug(payload.news_slug):
        raise HTTPException(status_code=404, detail="news item not found")
    repo.save_feedback(
        user_id=current_user.id,
        news_slug=payload.news_slug,
        useful=payload.useful,
        factual_error=payload.factual_error,
    )
    return {"saved": True}


@router.get(
    "/admin/product-analytics/overview",
    response_model=AnalyticsOverviewOut,
    dependencies=[Depends(require_permissions(["product_analytics:read"]))],
)
def overview(days: int = Query(default=7, ge=1, le=90), repo: AnalyticsRepositorySQL = Depends(get_analytics_repo)):
    data = repo.overview(days)
    data["note"] = (
        "Показатели основаны на реальных событиях "
        "за выбранный период; "
        "при недостатке данных выводы не статистически значимы."
    )
    return data


@router.post(
    "/admin/product-analytics/sample-size",
    response_model=SampleSizeOut,
    dependencies=[Depends(require_permissions(["product_analytics:read"]))],
)
def sample_size(payload: SampleSizeIn):
    try:
        if payload.metric_type == "binary":
            if payload.baseline is None or payload.expected is None:
                raise ValueError("baseline and expected conversion are required")
            result = proportion_sample_size(
                baseline=payload.baseline,
                expected=payload.expected,
                alpha=payload.alpha,
                power=payload.power,
                allocation_ratio=payload.allocation_ratio,
            )
        else:
            if payload.std_dev is None or payload.absolute_mde is None:
                raise ValueError("standard deviation and absolute MDE are required")
            result = continuous_sample_size(
                std_dev=payload.std_dev,
                mde=payload.absolute_mde,
                alpha=payload.alpha,
                power=payload.power,
                allocation_ratio=payload.allocation_ratio,
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    total = result["total"]
    estimated_days = (
        (total + payload.daily_traffic - 1) // payload.daily_traffic
        if payload.daily_traffic
        else None
    )
    return {
        **result,
        "estimated_days": estimated_days,
        "warning": "Fixed-horizon planning estimate. Do not peek repeatedly or decide by p-value alone.",
    }
