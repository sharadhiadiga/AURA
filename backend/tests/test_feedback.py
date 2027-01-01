"""Unit tests for reward computation and preference updates (TRD §10, §17.1)."""

from __future__ import annotations

import pytest

from app.core.config import get_config
from app.services.feedback import (
    compute_explicit_reward,
    compute_reward,
    compute_shifts,
    update_preferences,
)


def _init_prefs(cfg) -> dict:
    return {
        "affinity": {str(i): cfg.preference.affinity_init for i in range(8)},
        "bpm_pref": None,
        "bpm_tol": cfg.preference.bpm_tol,
        "track_penalty": {},
        "step": 0,
        "recent_rewards": [],
    }


def test_explicit_reward_mapping_and_validation() -> None:
    assert compute_explicit_reward(1) == pytest.approx(0.0)
    assert compute_explicit_reward(3) == pytest.approx(0.5)
    assert compute_explicit_reward(5) == pytest.approx(1.0)

    for bad in (None, 0, 6, -1, True, 3.5):
        with pytest.raises(ValueError, match="stars rating"):
            compute_explicit_reward(bad)  # type: ignore[arg-type]


def test_stress_to_calm_falling_arousal_gives_positive_effective_shift() -> None:
    # Pre: Stress (-0.4, 0.5), Target: (0.05, 0.25), Post: (-0.1, 0.1)
    shifts = compute_shifts((-0.4, 0.5), (-0.1, 0.1), (0.05, 0.25))

    # Raw signed arousal delta is negative (-0.4), effective shift is positive (+0.05)
    assert shifts["delta_a"] == pytest.approx(-0.4, abs=1e-6)
    assert shifts["delta_a_eff"] > 0.0
    assert shifts["delta_a_eff"] == pytest.approx(0.05, abs=1e-6)
    assert shifts["delta_v"] == pytest.approx(0.3, abs=1e-6)
    assert shifts["delta_v_eff"] == pytest.approx(0.15, abs=1e-6)


def test_shifts_moving_away_overshooting_and_zero() -> None:
    # Zero shift
    zero = compute_shifts((0.2, 0.3), (0.2, 0.3), (0.5, 0.0))
    assert zero == {
        "delta_v": 0.0,
        "delta_a": 0.0,
        "delta_v_eff": 0.0,
        "delta_a_eff": 0.0,
    }

    # Moving away from target -> negative effective shift
    away = compute_shifts((0.0, 0.2), (0.0, 0.6), (0.0, 0.0))
    assert away["delta_a_eff"] == pytest.approx(-0.2, abs=1e-6)

    # Overshooting target but ending closer -> positive; overshooting farther -> negative
    closer_overshoot = compute_shifts((0.0, 0.5), (0.0, -0.2), (0.0, 0.0))
    assert closer_overshoot["delta_a_eff"] == pytest.approx(0.15, abs=1e-6)

    farther_overshoot = compute_shifts((0.0, 0.5), (0.0, -0.7), (0.0, 0.0))
    assert farther_overshoot["delta_a_eff"] == pytest.approx(-0.1, abs=1e-6)


def test_compute_reward_extremes() -> None:
    cfg = get_config()

    # Best possible: 5 stars, full movement from (-1, -1) to target (1, 1)
    best = compute_reward(5, (-1.0, -1.0), (1.0, 1.0), (1.0, 1.0), cfg)
    assert best["r_explicit"] == pytest.approx(1.0)
    assert best["effective"] == {"valence": pytest.approx(1.0), "arousal": pytest.approx(1.0)}
    assert best["reward"] == pytest.approx(1.0, abs=1e-6)
    assert best["helped"] is True

    # Negative reward: 1 star, moving away from target (0, 0) to (1, 1)
    worst = compute_reward(1, (0.0, 0.0), (1.0, 1.0), (0.0, 0.0), cfg)
    assert worst["r_explicit"] == pytest.approx(0.0)
    assert worst["reward"] == pytest.approx(-0.3, abs=1e-6)
    assert worst["helped"] is False


def test_preference_update_decay_clipping_and_bpm() -> None:
    cfg = get_config()
    prefs = _init_prefs(cfg)

    # Step 0: eta_0 = 0.2, R = 0.5, cluster "2", track_bpm = 120, median = 100
    u1 = update_preferences(prefs, 0.5, 2, "trk_1", 120.0, 100.0, cfg)
    assert u1["step"] == 1
    assert u1["affinity"]["2"] == pytest.approx(0.5 + 0.2 * 0.5, abs=1e-6)
    assert u1["bpm_pref"] == pytest.approx(100.0 + 0.2 * 0.5 * (120.0 - 100.0), abs=1e-6)
    assert u1["cold_restarted"] is False

    # Step 1: eta_1 = 0.2 * 0.95 = 0.19; clip upper bound at 1.0
    u1["affinity"]["2"] = 0.95
    u2 = update_preferences(u1, 1.0, 2, "trk_1", 120.0, 100.0, cfg)
    assert u2["step"] == 2
    assert u2["affinity"]["2"] == 1.0

    # Clip lower bound at affinity_min (0.05)
    u2["affinity"]["3"] = 0.06
    u3 = update_preferences(u2, -0.5, 3, "trk_2", 120.0, 100.0, cfg)
    assert u3["affinity"]["3"] == pytest.approx(cfg.preference.affinity_min, abs=1e-6)


def test_negative_reward_penalty_and_cold_restart() -> None:
    cfg = get_config()
    prefs = _init_prefs(cfg)
    prefs["bpm_pref"] = 130.0
    prefs["affinity"]["0"] = 0.8

    # 4 negative rewards: penalty accumulates (0.3 -> 0.6 -> 0.8 cap), no cold restart yet
    state = prefs
    for i in range(4):
        state = update_preferences(state, -0.2, 0, "trk_bad", 140.0, 100.0, cfg)
        assert state["cold_restarted"] is False
        assert len(state["recent_rewards"]) == i + 1

    assert state["track_penalty"]["trk_bad"] == pytest.approx(
        cfg.preference.penalty_max, abs=1e-6
    )

    # 5th consecutive negative reward triggers cold restart
    restarted = update_preferences(state, -0.2, 0, "trk_bad", 140.0, 100.0, cfg)
    assert restarted["cold_restarted"] is True
    assert restarted["recent_rewards"] == []
    assert restarted["bpm_pref"] == pytest.approx(100.0, abs=1e-6)
    assert all(
        val == pytest.approx(cfg.preference.affinity_init, abs=1e-6)
        for val in restarted["affinity"].values()
    )
    # Cold restart preserves track_penalty and advances step per TRD §10.3
    assert restarted["track_penalty"]["trk_bad"] == pytest.approx(0.8, abs=1e-6)
    assert restarted["step"] == 5


def test_positive_reward_breaks_negative_streak() -> None:
    cfg = get_config()
    state = _init_prefs(cfg)

    for _ in range(4):
        state = update_preferences(state, -0.2, 1, "trk_a", 100.0, 100.0, cfg)
    # Positive reward breaks streak
    state = update_preferences(state, 0.3, 1, "trk_b", 100.0, 100.0, cfg)
    # Next negative does not trigger cold restart
    state = update_preferences(state, -0.2, 1, "trk_a", 100.0, 100.0, cfg)
    assert state["cold_restarted"] is False
