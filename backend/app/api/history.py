"""Emotion history, dashboard insights, and research export endpoints (TRD §13.4)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import get_app_config, get_current_user_id, get_repo
from app.core.config import AuraConfig
from app.core.errors import AppError
from app.db.repositories import AuraRepository
from app.schemas.history import HistoryResponse, InsightsResponse
from app.services.insights import (
    build_history_items,
    build_insights,
    build_research_export_csv,
)

router = APIRouter(tags=["history"])


def _normalize_dt(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@router.get("/history", response_model=HistoryResponse)
async def get_history(
    from_ts: datetime | None = Query(default=None, alias="from"),
    to_ts: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=100, ge=1, le=500),
    user_id: str = Depends(get_current_user_id),
    repo: AuraRepository = Depends(get_repo),
) -> HistoryResponse:
    """Return user-scoped emotion history filtered by optional date range."""
    start_dt = _normalize_dt(from_ts)
    end_dt = _normalize_dt(to_ts)
    if start_dt is not None and end_dt is not None and start_dt > end_dt:
        raise AppError(
            status_code=422,
            code="invalid_date_range",
            message="'from' must be earlier than or equal to 'to'",
        )

    events = await repo.list_emotion_events(
        user_id,
        from_ts=start_dt,
        to_ts=end_dt,
        limit=limit,
    )
    return HistoryResponse(events=build_history_items(events))


@router.get("/insights", response_model=InsightsResponse)
async def get_insights(
    user_id: str = Depends(get_current_user_id),
    config: AuraConfig = Depends(get_app_config),
    repo: AuraRepository = Depends(get_repo),
) -> InsightsResponse:
    """Return dashboard state distribution, 7-day trend, top clusters, and interventions."""
    events = await repo.list_emotion_events(user_id)
    interventions = await repo.list_interventions(user_id)
    tracks = await repo.list_tracks()
    tracks_by_id = {str(t.get("track_id", "")): t for t in tracks}

    summary = build_insights(
        events,
        interventions,
        tracks_by_id,
        trend_days=config.safety.persistent_negative.days,
    )
    return InsightsResponse(**summary)


@router.get("/export")
async def export_research_csv(
    user_id: str = Depends(get_current_user_id),
    repo: AuraRepository = Depends(get_repo),
) -> Response:
    """Export research CSV only when participant has active research_use consent."""
    consents = await repo.get_consents(user_id)
    if consents is None or not bool(consents.get("research_use", False)):
        raise AppError(
            status_code=403,
            code="consent_missing",
            message="Research-use consent is required to export data",
        )

    events = await repo.list_emotion_events(user_id)
    interventions = await repo.list_interventions(user_id)
    tracks = await repo.list_tracks()
    tracks_by_id = {str(t.get("track_id", "")): t for t in tracks}

    csv_content = build_research_export_csv(events, interventions, tracks_by_id)
    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="aura_research_export.csv"',
            "Cache-Control": "no-store",
        },
    )
