"""Unit tests for V-A mapping, state classification, and target selection (TRD §8, §9.1, §17.2)."""

from __future__ import annotations

import pytest

from app.core.config import get_config
from app.services.state import classify_state, map_to_va, select_target


@pytest.mark.parametrize(
    ("valence", "arousal", "state_conf", "expected"),
    [
        (-0.30, 0.50, 0.80, "stress"),
        (0.30, 0.00, 0.70, "calm"),
        (0.30, 0.50, 0.70, "focus"),
        (0.00, -0.40, 0.90, "fatigue"),
        (0.00, 0.50, 0.90, "ambiguous"),
        (-0.30, 0.00, 0.90, "ambiguous"),
        (0.30, 0.50, 0.50, "ambiguous"),
        (-0.30, 0.20, 0.90, "ambiguous"),
        (0.30, -0.20, 0.90, "calm"),
        (0.30, -0.21, 0.90, "fatigue"),
    ],
)
def test_trd_17_2_classification_vectors(
    valence: float,
    arousal: float,
    state_conf: float,
    expected: str,
) -> None:
    cfg = get_config()
    assert classify_state(valence, arousal, state_conf, cfg) == expected


def test_classify_state_respects_custom_gate() -> None:
    cfg = get_config()
    # Confidence 0.55 fails default gate 0.6 but passes lowered gate 0.5
    assert classify_state(0.30, 0.50, 0.55, cfg, gate=0.5) == "focus"
    # Confidence 0.65 passes default gate 0.6 but fails raised gate 0.7
    assert classify_state(0.30, 0.50, 0.65, cfg, gate=0.7) == "ambiguous"


def test_map_to_va_prototypes_and_clamping() -> None:
    cfg = get_config()
    # 100% happy -> (0.8, 0.5)
    happy_vec = [0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    assert map_to_va(happy_vec, cfg) == pytest.approx((0.8, 0.5), abs=1e-6)

    # 100% calm -> (0.6, -0.5)
    calm_vec = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]
    assert map_to_va(calm_vec, cfg) == pytest.approx((0.6, -0.5), abs=1e-6)

    # Clamping when unnormalized weights exceed [-1, 1]
    overshoot = [0.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    v, a = map_to_va(overshoot, cfg)
    assert v == 1.0
    assert a == 1.0


def test_select_target_regulate_stress_and_fatigue() -> None:
    cfg = get_config()

    # Stress -> Calm, midpoint with calm centroid (0.5, 0.0)
    stress_target = select_target("stress", -0.30, 0.50, cfg)
    assert stress_target["mode"] == "regulate"
    assert stress_target["state"] == "calm"
    assert stress_target["valence"] == pytest.approx((-0.30 + 0.5) / 2.0, abs=1e-6)
    assert stress_target["arousal"] == pytest.approx((0.50 + 0.0) / 2.0, abs=1e-6)

    # Fatigue -> Focus, midpoint with focus centroid (0.4, 0.5)
    fatigue_target = select_target("fatigue", -0.20, -0.40, cfg)
    assert fatigue_target["mode"] == "regulate"
    assert fatigue_target["state"] == "focus"
    assert fatigue_target["valence"] == pytest.approx((-0.20 + 0.4) / 2.0, abs=1e-6)
    assert fatigue_target["arousal"] == pytest.approx((-0.40 + 0.5) / 2.0, abs=1e-6)


def test_select_target_maintain_calm_and_focus() -> None:
    cfg = get_config()

    calm_target = select_target("calm", 0.30, 0.00, cfg)
    assert calm_target == {
        "mode": "maintain",
        "state": "calm",
        "valence": 0.30,
        "arousal": 0.00,
    }

    focus_target = select_target("focus", 0.35, 0.45, cfg)
    assert focus_target == {
        "mode": "maintain",
        "state": "focus",
        "valence": 0.35,
        "arousal": 0.45,
    }


def test_select_target_ambiguous_uses_nearest_centroid() -> None:
    cfg = get_config()

    # (-0.35, 0.45) is nearest to stress centroid (-0.4, 0.5) -> regulate to calm
    near_stress = select_target("ambiguous", -0.35, 0.45, cfg)
    assert near_stress["mode"] == "regulate"
    assert near_stress["state"] == "calm"
    assert near_stress["valence"] == pytest.approx((-0.35 + 0.5) / 2.0, abs=1e-6)
    assert near_stress["arousal"] == pytest.approx((0.45 + 0.0) / 2.0, abs=1e-6)

    # (0.45, 0.05) is nearest to calm centroid (0.5, 0.0) -> maintain calm
    near_calm = select_target("ambiguous", 0.45, 0.05, cfg)
    assert near_calm["mode"] == "maintain"
    assert near_calm["state"] == "calm"
    assert near_calm["valence"] == pytest.approx(0.45, abs=1e-6)
    assert near_calm["arousal"] == pytest.approx(0.05, abs=1e-6)


def test_select_target_unknown_state_raises() -> None:
    cfg = get_config()
    with pytest.raises(ValueError, match="Unknown affective state"):
        select_target("excited", 0.5, 0.5, cfg)
