"""User consent, settings, and data deletion endpoints (TRD §13.1)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_app_config, get_current_user_id, get_repo
from app.core.config import AuraConfig
from app.core.errors import AppError
from app.db.repositories import AuraRepository
from app.schemas.auth import ConsentsPayload, SettingsUpdateRequest

router = APIRouter(prefix="/me", tags=["me"])


@router.put("/consents", response_model=ConsentsPayload)
async def update_consents(
    body: ConsentsPayload,
    user_id: str = Depends(get_current_user_id),
    repo: AuraRepository = Depends(get_repo),
) -> ConsentsPayload:
    """Update sensor and data consents; revocations take effect immediately."""
    updated = await repo.update_consents(user_id, body.model_dump())
    if updated is None:
        raise AppError(
            status_code=404,
            code="not_found",
            message="Consent record not found",
        )
    return ConsentsPayload(
        camera=updated["camera"],
        microphone=updated["microphone"],
        text=updated["text"],
        behavior=updated["behavior"],
        store_text=updated["store_text"],
        research_use=updated["research_use"],
    )


@router.put("/settings")
async def update_settings(
    body: SettingsUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    config: AuraConfig = Depends(get_app_config),
    repo: AuraRepository = Depends(get_repo),
) -> dict[str, str | float]:
    """Update user region and optional confidence gate override."""
    if body.gate_override is not None:
        gate_min = config.confidence_gate.min
        gate_max = config.confidence_gate.max
        if not (gate_min <= body.gate_override <= gate_max):
            raise AppError(
                status_code=422,
                code="invalid_gate",
                message=f"gate_override must be between {gate_min} and {gate_max}",
            )

    gate_override_provided = "gate_override" in body.model_fields_set
    updated = await repo.update_settings(
        user_id,
        region=body.region,
        gate_override=body.gate_override,
        gate_override_provided=gate_override_provided,
        default_gate=config.confidence_gate.default,
    )
    if updated is None:
        raise AppError(status_code=404, code="not_found", message="User not found")
    return {"region": updated["region"], "gate": updated["gate"]}


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    user_id: str = Depends(get_current_user_id),
    repo: AuraRepository = Depends(get_repo),
) -> Response:
    """Delete all user data across every collection (FR-11)."""
    await repo.delete_all_user_data(user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
