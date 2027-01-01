"""Per-user confidence-gate calibration logic per PRD §6.5."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.core.config import AuraConfig
from app.services.state import region_of


def is_genuine_event(event: Mapping[str, Any]) -> bool:
    """Return True only when an event represents genuine, non-stub, non-fallback inference."""
    return not bool(event.get("stub", False)) and not bool(
        event.get("crisis_fallback", False)
    )


def _extract_self_report_va(event: Mapping[str, Any]) -> tuple[float, float] | None:
    sr = event.get("self_report")
    if not isinstance(sr, Mapping):
        return None
    val = sr.get("valence")
    aro = sr.get("arousal")
    if (
        isinstance(val, bool)
        or isinstance(aro, bool)
        or not isinstance(val, (int, float))
        or not isinstance(aro, (int, float))
    ):
        return None
    return float(val), float(aro)


def evaluate_user_gate_calibration(
    events: Sequence[Mapping[str, Any]],
    current_gate: float,
    config: AuraConfig,
    *,
    last_calibrated_count: int = 0,
    manual_override: float | None = None,
) -> tuple[float, int, bool]:
    """Adjust user's confidence gate per PRD §6.5 using genuine self-reported events.

    Returns ``(new_gate, genuine_self_report_count, changed)``.
    """
    if manual_override is not None:
        return current_gate, last_calibrated_count, False

    cg = config.confidence_gate
    genuine_sr_events: list[tuple[str, tuple[float, float]]] = []
    for event in events:
        if not is_genuine_event(event):
            continue
        sr_va = _extract_self_report_va(event)
        if sr_va is None:
            continue
        fused = event.get("fused")
        if not isinstance(fused, Mapping):
            continue
        state = str(fused.get("state", "ambiguous"))
        genuine_sr_events.append((state, sr_va))

    sr_count = len(genuine_sr_events)
    if sr_count < cg.calibration_min_events or sr_count <= last_calibrated_count:
        return current_gate, last_calibrated_count, False

    ambiguous_count = sum(1 for state, _ in genuine_sr_events if state == "ambiguous")
    ambiguous_rate = ambiguous_count / sr_count

    comparable = 0
    disagreements = 0
    for state, (sr_v, sr_a) in genuine_sr_events:
        if state == "ambiguous":
            continue
        sr_state = region_of(sr_v, sr_a, config)
        if sr_state is None:
            continue
        comparable += 1
        if state != sr_state:
            disagreements += 1

    disagreement_rate = (disagreements / comparable) if comparable > 0 else 0.0

    delta = 0.0
    if ambiguous_rate > cg.ambiguous_rate_threshold:
        delta -= cg.adjust_step
    if disagreement_rate > cg.disagreement_threshold:
        delta += cg.adjust_step

    new_gate = round(max(cg.min, min(cg.max, current_gate + delta)), 4)
    return new_gate, sr_count, abs(new_gate - current_gate) > 1e-9
