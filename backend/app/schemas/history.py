"""Schemas for history and dashboard insights endpoints (TRD §13.4)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.schemas.checkin import FusedOutput


class HistoryEventItem(BaseModel):
    """Single emotion event returned by GET /v1/history."""

    event_id: str
    session_id: str
    ts: str
    kind: str
    intervention_id: str | None = None
    fused: FusedOutput
    weights: dict[str, float]
    self_report: dict[str, float | None]
    safety_flag: str | None = None
    stub: bool = False
    crisis_fallback: bool = False
    text_stored: str | None = None


class HistoryResponse(BaseModel):
    """Response for GET /v1/history."""

    events: list[HistoryEventItem]


class StateDistributionBucket(BaseModel):
    """Count and fraction for a single state in insights."""

    count: int
    fraction: float


class StressTrendDay(BaseModel):
    """Daily stress and mean V-A summary for the 7-day trend."""

    date: str
    total_count: int
    stress_count: int
    stress_rate: float
    mean_valence: float | None = None
    mean_arousal: float | None = None


class TopClusterItem(BaseModel):
    """Top style cluster aggregated by mean reward over genuine interventions."""

    style_cluster: int | str
    count: int
    mean_reward: float
    mean_rating: float | None = None


class InsightInterventionItem(BaseModel):
    """Intervention summary entry in GET /v1/insights."""

    intervention_id: str
    track_id: str
    track_title: str
    style_cluster: int | str
    pre_event_id: str
    post_event_id: str | None = None
    target: dict[str, Any]
    rating: int | None = None
    delta: dict[str, float | None]
    effective: dict[str, float | None]
    reward: float | None = None
    helped: bool | None = None
    control: bool = False
    simulated: bool = False
    started_at: str
    completed_at: str | None = None


class InsightsResponse(BaseModel):
    """Response for GET /v1/insights (TRD §13.4)."""

    total_events: int
    simulated_events_excluded: int
    crisis_fallback_events_excluded: int
    simulated_interventions_excluded: int
    state_distribution: dict[str, StateDistributionBucket]
    stress_trend_7d: list[StressTrendDay]
    top_clusters: list[TopClusterItem]
    interventions: list[InsightInterventionItem]
