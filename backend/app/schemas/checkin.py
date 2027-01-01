"""Check-in request/response schemas per TRD §13.2."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SelfReportInput(BaseModel):
    """Optional manual V-A self-report slider (stored, never fused)."""

    valence: float = Field(ge=-1.0, le=1.0)
    arousal: float = Field(ge=-1.0, le=1.0)


class ModalityOutput(BaseModel):
    """Per-modality prediction summary in check-in response."""

    probs: dict[str, float]
    confidence: float
    va: list[float] | None = None
    stub: bool = False


class SupportResourcesOutput(BaseModel):
    """Region-configurable non-clinical support notice and helplines."""

    notice: str
    global_resources: list[str]
    regional_resources: list[str]


class FusedOutput(BaseModel):
    """Fused affective state output."""

    valence: float
    arousal: float
    state: str
    state_confidence: float
    ambiguous: bool


class TargetOutput(BaseModel):
    """Target state and coordinates for music recommendation."""

    mode: str
    state: str
    valence: float
    arousal: float


class SafetyOutput(BaseModel):
    """Safety escalation flags."""

    flag: str | None = None
    show_support: bool = False


class CheckinResponse(BaseModel):
    """Response shape for POST /v1/checkin (TRD §13.2)."""

    event_id: str
    modalities: dict[str, ModalityOutput | None]
    skipped: list[str]
    weights: dict[str, float]
    fused: FusedOutput
    target: TargetOutput
    safety: SafetyOutput
    resources: SupportResourcesOutput | None = None
    stub: bool = False
