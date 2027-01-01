"""Auth, consent, and user settings schemas per TRD §13.1."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ConsentsPayload(BaseModel):
    """Per-sensor and data-handling consent flags."""

    camera: bool = False
    microphone: bool = False
    text: bool = False
    behavior: bool = False
    store_text: bool = False
    research_use: bool = False


class AuthStartRequest(BaseModel):
    """Onboarding request requiring 18+ age confirmation."""

    age_confirmed_18_plus: bool
    consents: ConsentsPayload


class AuthStartResponse(BaseModel):
    """Issued pseudonymous user_id and JWT."""

    user_id: str
    token: str


class SettingsUpdateRequest(BaseModel):
    """User settings update payload."""

    region: str | None = Field(default=None, min_length=2, max_length=16)
    gate_override: float | None = None
