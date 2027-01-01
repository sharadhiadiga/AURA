"""Authentication and onboarding endpoints (TRD §13.1)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from app.api.deps import get_app_config, get_repo, get_settings
from app.core.config import AuraConfig
from app.core.errors import AppError
from app.core.security import EnvSettings, create_access_token, generate_id
from app.db.repositories import AuraRepository
from app.schemas.auth import AuthStartRequest, AuthStartResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/start", response_model=AuthStartResponse)
async def start_auth(
    body: AuthStartRequest,
    config: AuraConfig = Depends(get_app_config),
    repo: AuraRepository = Depends(get_repo),
    settings: EnvSettings = Depends(get_settings),
) -> AuthStartResponse:
    """Register a pseudonymous 18+ user with initial consents and issue a JWT."""
    if not body.age_confirmed_18_plus:
        raise AppError(
            status_code=400,
            code="age_confirmation_required",
            message="Users must confirm they are 18 years or older",
        )

    now = datetime.now(UTC)
    user_id = generate_id("usr")
    consents_dict = body.consents.model_dump()

    user_doc = {
        "user_id": user_id,
        "created_at": now,
        "region": "GLOBAL",
        "gate": config.confidence_gate.default,
        "settings": {},
    }
    consent_doc = {
        "user_id": user_id,
        **consents_dict,
        "updated_at": now,
        "created_at": now,
    }
    pref_doc = {
        "user_id": user_id,
        "affinity": {str(i): config.preference.affinity_init for i in range(8)},
        "bpm_pref": None,
        "bpm_tol": config.preference.bpm_tol,
        "track_penalty": {},
        "step": 0,
        "recent_rewards": [],
        "created_at": now,
    }

    await repo.create_user_bundle(user_doc, consent_doc, pref_doc)
    token = create_access_token(user_id, settings=settings)
    return AuthStartResponse(user_id=user_id, token=token)
