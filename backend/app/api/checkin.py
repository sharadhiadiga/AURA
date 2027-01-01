"""Integrated multimodal check-in endpoint (TRD §5–9, §12, §13.2)."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import (
    get_app_config,
    get_current_user_id,
    get_model_registry,
    get_repo,
)
from app.api.multipart_guard import ParsedCheckinPayload, parse_checkin_payload
from app.core.config import AuraConfig
from app.core.errors import AppError
from app.core.security import generate_id
from app.db.repositories import AuraRepository
from app.inference.base import ModalityResult
from app.inference.registry import ModelRegistry
from app.schemas.checkin import (
    CheckinResponse,
    FusedOutput,
    ModalityOutput,
    SafetyOutput,
    SelfReportInput,
    SupportResourcesOutput,
    TargetOutput,
)
from app.services.calibration import evaluate_user_gate_calibration, is_genuine_event
from app.services.fusion import NoModalitiesError, compute_state_confidence, fuse
from app.services.safety import (
    check_crisis_language,
    check_persistent_negative,
    get_support_resources,
)
from app.services.state import classify_state, map_to_va, select_target

logger = logging.getLogger(__name__)

router = APIRouter(tags=["checkin"])

VALID_KINDS = {"pre", "post", "standalone"}
MODALITIES_ORDER: tuple[str, ...] = ("face", "speech", "text")


def _format_modality_output(
    res: ModalityResult | None,
    labels: list[str],
    *,
    is_stub: bool,
) -> ModalityOutput | None:
    if res is None:
        return None
    probs_dict = {
        label: round(float(prob), 6)
        for label, prob in zip(labels, res["probs"], strict=True)
    }
    va_raw = res.get("extra", {}).get("va")
    va_list = [round(float(va_raw[0]), 6), round(float(va_raw[1]), 6)] if va_raw else None
    return ModalityOutput(
        probs=probs_dict,
        confidence=round(float(res["confidence"]), 6),
        va=va_list,
        stub=is_stub,
    )


@router.post("/checkin", response_model=CheckinResponse)
async def checkin(
    request: Request,
    user_id: str = Depends(get_current_user_id),
    config: AuraConfig = Depends(get_app_config),
    repo: AuraRepository = Depends(get_repo),
    registry: ModelRegistry = Depends(get_model_registry),
) -> CheckinResponse:
    """Process a multimodal check-in through inference, fusion, state, target, and safety."""
    payload: ParsedCheckinPayload = await parse_checkin_payload(request, config.limits)
    try:
        del payload.behavior  # Reserved, ignored in MVP per TRD §13.2

        if payload.kind not in VALID_KINDS:
            raise AppError(
                status_code=422,
                code="invalid_kind",
                message=f"kind must be one of {sorted(VALID_KINDS)}",
            )

        if payload.kind == "post":
            if not payload.intervention_id:
                raise AppError(
                    status_code=422,
                    code="missing_intervention_id",
                    message="intervention_id is required when kind='post'",
                )
            intervention = await repo.get_intervention(payload.intervention_id, user_id)
            if intervention is None:
                raise AppError(
                    status_code=404,
                    code="intervention_not_found",
                    message="Intervention not found",
                )
            if intervention.get("completed_at") is not None:
                raise AppError(
                    status_code=409,
                    code="intervention_already_completed",
                    message="Intervention has already been completed",
                )

        parsed_self_report: SelfReportInput | None = None
        if payload.self_report is not None and payload.self_report.strip():
            try:
                loaded_sr = json.loads(payload.self_report)
                if not isinstance(loaded_sr, dict):
                    raise ValueError("self_report must be a JSON object")
                parsed_self_report = SelfReportInput.model_validate(loaded_sr)
            except Exception as exc:
                raise AppError(
                    status_code=422,
                    code="invalid_self_report",
                    message="self_report must be valid JSON with valence/arousal in [-1, 1]",
                ) from exc

        has_face = len(payload.frames) > 0
        has_speech = payload.audio is not None
        has_text = bool(payload.text and payload.text.strip())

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

        submitted = {"face": has_face, "speech": has_speech, "text": has_text}
        allowed = {
            "face": bool(consents.get("camera", False)),
            "speech": bool(consents.get("microphone", False)),
            "text": bool(consents.get("text", False)),
        }

        consented_modalities = [
            m for m in MODALITIES_ORDER if submitted[m] and allowed[m]
        ]
        if not consented_modalities:
            raise AppError(
                status_code=403,
                code="consent_missing",
                message="Consent is required for at least one submitted modality",
            )

        # Crisis check runs before model inference and independently of model availability
        consented_text = payload.text if (has_text and allowed["text"]) else None
        crisis_detected = check_crisis_language(consented_text, config)

        inference_inputs: dict[str, Any] = {
            "face": list(payload.frames) if "face" in consented_modalities else None,
            "speech": payload.audio if "speech" in consented_modalities else None,
            "text": consented_text if "text" in consented_modalities else None,
        }

        outcomes = await registry.run_concurrent(
            inference_inputs,
            consented_modalities,
            num_classes=len(config.labels),
        )
    finally:
        # Guarantee raw image frames and audio bytes are discarded from memory
        payload.clear()

    results: dict[str, ModalityResult | None] = {m: None for m in MODALITIES_ORDER}
    statuses: dict[str, str] = {m: "skipped" for m in MODALITIES_ORDER}
    for mod in consented_modalities:
        res, status = outcomes[mod]
        results[mod] = res
        statuses[mod] = status

    active_results = {m: r for m, r in results.items() if r is not None}
    user = await repo.get_user(user_id) or {}
    region = user.get("region")
    now = datetime.now(UTC)

    crisis_fallback = False
    stub_used = False
    weights_out: dict[str, float] = {}

    if not active_results:
        if crisis_detected:
            crisis_fallback = True
            valence = 0.0
            arousal = 0.0
            state = "ambiguous"
            state_conf = 0.0
            ambiguous = True
            target = {"mode": "maintain", "state": "calm", "valence": 0.0, "arousal": 0.0}
        else:
            all_unavailable = all(
                statuses[m] == "unavailable" for m in consented_modalities
            )
            if all_unavailable:
                raise AppError(
                    status_code=503,
                    code="model_unavailable",
                    message="Modality inference models are unavailable",
                )
            raise AppError(
                status_code=422,
                code="no_modalities",
                message="No usable modality predictions could be obtained from input",
            )
    else:
        try:
            e_fused, raw_weights = fuse(results, num_classes=len(config.labels))
        except NoModalitiesError as exc:
            raise AppError(
                status_code=422,
                code="no_modalities",
                message="No active modalities available for fusion",
            ) from exc

        valence, arousal = map_to_va(e_fused, config)
        state_conf = compute_state_confidence(results, raw_weights)
        gate = float(user.get("gate", config.confidence_gate.default))
        state = classify_state(valence, arousal, state_conf, config, gate=gate)
        ambiguous = state == "ambiguous"
        target = select_target(state, valence, arousal, config)

        weights_out = {
            m: round(float(raw_weights[m]), 6)
            for m in MODALITIES_ORDER
            if m in active_results
        }
        stub_used = any(statuses[m] == "stub" for m in active_results)

    modalities_out: dict[str, ModalityOutput | None] = {
        m: _format_modality_output(
            results[m],
            config.labels,
            is_stub=(statuses[m] == "stub"),
        )
        for m in MODALITIES_ORDER
    }
    skipped = [m for m in MODALITIES_ORDER if results[m] is None]

    # Safety evaluation (crisis takes precedence; stubs/fallbacks never count as negative history)
    safety_flag: str | None = None
    show_support = False
    resources_out: SupportResourcesOutput | None = None

    if crisis_detected:
        safety_flag = "crisis_language"
        show_support = True
        res_dict = get_support_resources(region, config)
        resources_out = SupportResourcesOutput(**res_dict)
    elif not stub_used and not crisis_fallback:
        pn_days = config.safety.persistent_negative.days
        recent_raw = await repo.list_emotion_events(
            user_id,
            from_ts=now - timedelta(days=pn_days + 1),
        )
        genuine_recent = [e for e in recent_raw if is_genuine_event(e)]
        genuine_recent.append({"ts": now, "fused": {"valence": valence}})
        if check_persistent_negative(
            genuine_recent,
            config,
            now=now,
            last_shown_at=user.get("last_persistent_alert_at"),
        ):
            safety_flag = "persistent_negative"
            show_support = True
            res_dict = get_support_resources(region, config)
            resources_out = SupportResourcesOutput(**res_dict)
            await repo.update_last_persistent_alert(user_id, now)

    resolved_session_id = payload.session_id or generate_id("ses")
    await repo.ensure_session(user_id, resolved_session_id)

    event_id = generate_id("evt")
    store_text = bool(consents.get("store_text", False))
    stored_text_val = (
        consented_text
        if (store_text and consented_text is not None and not crisis_detected)
        else None
    )

    fused_out = FusedOutput(
        valence=round(float(valence), 6),
        arousal=round(float(arousal), 6),
        state=state,
        state_confidence=round(float(state_conf), 6),
        ambiguous=ambiguous,
    )
    target_out = TargetOutput(
        mode=str(target["mode"]),
        state=str(target["state"]),
        valence=round(float(target["valence"]), 6),
        arousal=round(float(target["arousal"]), 6),
    )

    event_doc = {
        "event_id": event_id,
        "user_id": user_id,
        "session_id": resolved_session_id,
        "ts": now,
        "created_at": now,
        "kind": payload.kind,
        "intervention_id": payload.intervention_id,
        "modalities": {
            mod: (val.model_dump() if val is not None else None)
            for mod, val in modalities_out.items()
        },
        "weights": weights_out,
        "fused": fused_out.model_dump(),
        "self_report": (
            parsed_self_report.model_dump()
            if parsed_self_report is not None
            else {"valence": None, "arousal": None}
        ),
        "safety_flag": safety_flag,
        "stub": stub_used,
        "crisis_fallback": crisis_fallback,
        "text_stored": stored_text_val,
    }
    await repo.insert_emotion_event(event_doc)

    # PRD §6.5 per-user gate calibration (genuine self-reported events only)
    if parsed_self_report is not None and not stub_used and not crisis_fallback:
        user_settings = dict(user.get("settings") or {})
        manual_override = user_settings.get("gate_override")
        last_cal_count = int(user_settings.get("gate_calibrated_count", 0))
        if manual_override is None:
            all_events = await repo.list_emotion_events(user_id)
            new_gate, new_cal_count, gate_changed = evaluate_user_gate_calibration(
                all_events,
                float(user.get("gate", config.confidence_gate.default)),
                config,
                last_calibrated_count=last_cal_count,
                manual_override=manual_override,
            )
            if gate_changed or (
                new_cal_count > last_cal_count
                and new_cal_count >= config.confidence_gate.calibration_min_events
            ):
                await repo.update_user_gate(user_id, new_gate, new_cal_count)

    return CheckinResponse(
        event_id=event_id,
        modalities=modalities_out,
        skipped=skipped,
        weights=weights_out,
        fused=fused_out,
        target=target_out,
        safety=SafetyOutput(flag=safety_flag, show_support=show_support),
        resources=resources_out,
        stub=stub_used,
    )
