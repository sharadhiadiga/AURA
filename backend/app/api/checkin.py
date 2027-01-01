"""Check-in endpoint (Part 2 stub returning TRD §13.2 shape with stub=True)."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.api.deps import get_app_config, get_current_user_id, get_repo
from app.core.config import AuraConfig
from app.core.errors import AppError
from app.core.security import generate_id
from app.db.repositories import AuraRepository
from app.schemas.checkin import (
    CheckinResponse,
    FusedOutput,
    ModalityOutput,
    SafetyOutput,
    SelfReportInput,
    TargetOutput,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["checkin"])

MAX_FRAME_BYTES = 200 * 1024
MAX_AUDIO_BYTES = 200 * 1024
VALID_KINDS = {"pre", "post", "standalone"}


def _build_stub_probs(labels: list[str]) -> dict[str, float]:
    uniform = round(1.0 / len(labels), 6)
    probs = {label: uniform for label in labels}
    # Adjust first entry so probabilities sum cleanly to 1.0
    diff = round(1.0 - sum(probs.values()), 6)
    probs[labels[0]] = round(probs[labels[0]] + diff, 6)
    return probs


@router.post("/checkin", response_model=CheckinResponse)
async def checkin(
    session_id: str | None = Form(default=None),
    kind: str = Form(default="standalone"),
    intervention_id: str | None = Form(default=None),
    frames: list[UploadFile] = File(default=[]),
    audio: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
    behavior: str | None = Form(default=None),
    self_report: str | None = Form(default=None),
    user_id: str = Depends(get_current_user_id),
    config: AuraConfig = Depends(get_app_config),
    repo: AuraRepository = Depends(get_repo),
) -> CheckinResponse:
    """Process a multimodal check-in (Part 2 stub; never stores raw media)."""
    del behavior  # Reserved, ignored in MVP per TRD §13.2

    if kind not in VALID_KINDS:
        raise AppError(
            status_code=422,
            code="invalid_kind",
            message=f"kind must be one of {sorted(VALID_KINDS)}",
        )
    if kind == "post" and not intervention_id:
        raise AppError(
            status_code=422,
            code="missing_intervention_id",
            message="intervention_id is required when kind='post'",
        )

    parsed_self_report: SelfReportInput | None = None
    if self_report is not None and self_report.strip():
        try:
            parsed_self_report = SelfReportInput.model_validate(json.loads(self_report))
        except Exception as exc:
            raise AppError(
                status_code=422,
                code="invalid_self_report",
                message="self_report must be valid JSON with valence/arousal in [-1, 1]",
            ) from exc

    # Enforce size limits from config & TRD §13.2 without persisting raw media
    if len(frames) > config.limits.max_frames:
        raise AppError(
            status_code=413,
            code="payload_too_large",
            message=f"At most {config.limits.max_frames} frames are allowed",
        )
    for frame in frames:
        data = await frame.read()
        if len(data) > MAX_FRAME_BYTES:
            raise AppError(
                status_code=413,
                code="payload_too_large",
                message="Each frame must be <= 200 KB",
            )

    if audio is not None:
        audio_bytes = await audio.read()
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            raise AppError(
                status_code=413,
                code="payload_too_large",
                message="Audio payload must be <= 200 KB",
            )

    if text is not None and len(text) > config.limits.max_text_chars:
        raise AppError(
            status_code=413,
            code="payload_too_large",
            message=f"Text must be <= {config.limits.max_text_chars} characters",
        )

    has_face = len(frames) > 0
    has_speech = audio is not None
    has_text = bool(text and text.strip())

    if not (has_face or has_speech or has_text):
        raise AppError(
            status_code=422,
            code="no_modalities",
            message="At least one modality (frames, audio, or text) is required",
        )

    consents = await repo.get_consents(user_id)
    if consents is None:
        raise AppError(
            status_code=403,
            code="consent_missing",
            message="User consent record is missing",
        )

    submitted = {
        "face": has_face,
        "speech": has_speech,
        "text": has_text,
    }
    allowed = {
        "face": bool(consents.get("camera", False)),
        "speech": bool(consents.get("microphone", False)),
        "text": bool(consents.get("text", False)),
    }

    active_modalities = [m for m, present in submitted.items() if present and allowed[m]]
    if not active_modalities:
        raise AppError(
            status_code=403,
            code="consent_missing",
            message="Consent is required for at least one submitted modality",
        )

    skipped = [m for m in ("face", "speech", "text") if m not in active_modalities]

    logger.warning(
        "Returning Part 2 stub check-in response (models not wired until Part 6)"
    )

    stub_probs = _build_stub_probs(config.labels)
    modalities_out: dict[str, ModalityOutput | None] = {}
    for mod in ("face", "speech", "text"):
        if mod in active_modalities:
            modalities_out[mod] = ModalityOutput(
                probs=stub_probs,
                confidence=round(1.0 / len(config.labels), 4),
                va=[0.0, 0.0] if mod == "face" else None,
            )
        else:
            modalities_out[mod] = None

    equal_weight = round(1.0 / len(active_modalities), 4)
    weights_out = {mod: equal_weight for mod in active_modalities}

    resolved_session_id = session_id or generate_id("ses")
    await repo.ensure_session(user_id, resolved_session_id)

    event_id = generate_id("evt")
    now = datetime.now(UTC)
    store_text = bool(consents.get("store_text", False))
    event_doc = {
        "event_id": event_id,
        "user_id": user_id,
        "session_id": resolved_session_id,
        "ts": now,
        "created_at": now,
        "kind": kind,
        "intervention_id": intervention_id,
        "modalities": {
            mod: (val.model_dump() if val is not None else None)
            for mod, val in modalities_out.items()
        },
        "weights": weights_out,
        "fused": {
            "valence": 0.0,
            "arousal": 0.0,
            "state": "ambiguous",
            "state_confidence": round(1.0 / len(config.labels), 4),
        },
        "self_report": (
            parsed_self_report.model_dump()
            if parsed_self_report is not None
            else {"valence": None, "arousal": None}
        ),
        "safety_flag": None,
        "text_stored": text if (store_text and has_text and allowed["text"]) else None,
    }
    await repo.insert_emotion_event(event_doc)

    return CheckinResponse(
        event_id=event_id,
        modalities=modalities_out,
        skipped=skipped,
        weights=weights_out,
        fused=FusedOutput(
            valence=0.0,
            arousal=0.0,
            state="ambiguous",
            state_confidence=round(1.0 / len(config.labels), 4),
            ambiguous=True,
        ),
        target=TargetOutput(
            mode="maintain",
            state="calm",
            valence=0.0,
            arousal=0.0,
        ),
        safety=SafetyOutput(flag=None, show_support=False),
        stub=True,
    )
