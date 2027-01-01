"""Recommendation and intervention schemas per TRD §13.3."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RecommendedTrack(BaseModel):
    """Single recommended track entry."""

    track_id: str
    title: str
    score: float = Field(ge=0.0, le=1.0)
    base: float = Field(ge=0.0, le=1.0)
    prior: float = Field(ge=0.0, le=1.0)
    bpm: float
    style_cluster: int | str
    duration_s: float
    audio_url: str
    valence: float
    arousal: float
    source: str


class RecommendationsResponse(BaseModel):
    """Response for GET /v1/recommendations."""

    tracks: list[RecommendedTrack]


class InterventionCreateRequest(BaseModel):
    """Request body for POST /v1/interventions."""

    pre_event_id: str
    track_id: str
    target: dict[str, Any]
    control: bool = False


class InterventionCreateResponse(BaseModel):
    """Response for POST /v1/interventions."""

    intervention_id: str


class InterventionCompleteRequest(BaseModel):
    """Request body for POST /v1/interventions/{id}/complete."""

    post_event_id: str
    rating: int = Field(ge=1, le=5)


class InterventionCompleteResponse(BaseModel):
    """Response for POST /v1/interventions/{id}/complete."""

    delta: dict[str, float]
    effective: dict[str, float]
    reward: float
    helped: bool
    simulated: bool = False
