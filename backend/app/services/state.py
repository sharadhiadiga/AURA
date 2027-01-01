"""Valence-arousal mapping, state classification, and target selection (TRD §8, §9.1)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, TypedDict

from app.core.config import AuraConfig


class TargetResult(TypedDict):
    """Target affective state and V-A coordinates for music recommendation."""

    mode: Literal["regulate", "maintain"]
    state: str
    valence: float
    arousal: float


def _clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def map_to_va(e_fused: Sequence[float], config: AuraConfig) -> tuple[float, float]:
    """Map an 8-class fused probability vector to (V, A) clamped to [-1, 1]."""
    if len(e_fused) != len(config.labels):
        raise ValueError(
            f"e_fused length must be {len(config.labels)} (got {len(e_fused)})"
        )

    valence = 0.0
    arousal = 0.0
    for prob, label in zip(e_fused, config.labels, strict=True):
        proto_v, proto_a = config.va_prototypes[label]
        valence += prob * proto_v
        arousal += prob * proto_a

    return _clamp(valence), _clamp(arousal)


def region_of(valence: float, arousal: float, config: AuraConfig) -> str | None:
    """Return the V-A state region per TRD §8.2, or None for ambiguous regions."""
    s = config.states
    if valence < s.stress.v_max and arousal > s.stress.a_min:
        return "stress"
    if valence > s.calm.v_min and s.calm.a_min <= arousal <= s.calm.a_max:
        return "calm"
    if valence > s.focus.v_min and arousal > s.focus.a_min:
        return "focus"
    if arousal < s.fatigue.a_max:
        return "fatigue"
    return None


def classify_state(
    valence: float,
    arousal: float,
    state_conf: float,
    config: AuraConfig,
    gate: float | None = None,
) -> str:
    """Classify (V, A, state_conf) into a state or 'ambiguous' (TRD §8.3)."""
    effective_gate = config.confidence_gate.default if gate is None else gate
    region = region_of(valence, arousal, config)
    if region is None or state_conf <= effective_gate:
        return "ambiguous"
    return region


def _nearest_centroid_state(
    valence: float,
    arousal: float,
    config: AuraConfig,
) -> str:
    return min(
        config.centroids,
        key=lambda name: (
            (valence - config.centroids[name][0]) ** 2
            + (arousal - config.centroids[name][1]) ** 2
        ),
    )


def select_target(
    state: str,
    valence: float,
    arousal: float,
    config: AuraConfig,
) -> TargetResult:
    """Select target mode, state, and (V*, A*) coordinates per TRD §9.1."""
    if state == "ambiguous":
        effective_state = _nearest_centroid_state(valence, arousal, config)
    elif state in config.targets:
        effective_state = state
    else:
        raise ValueError(f"Unknown affective state: '{state}'")

    rule = config.targets[effective_state]
    if rule == "maintain":
        return {
            "mode": "maintain",
            "state": effective_state,
            "valence": valence,
            "arousal": arousal,
        }

    target_v, target_a = config.centroids[rule]
    return {
        "mode": "regulate",
        "state": rule,
        "valence": (valence + target_v) / 2.0,
        "arousal": (arousal + target_a) / 2.0,
    }
