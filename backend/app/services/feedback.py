"""Reward computation and preference personalization (TRD §10)."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, TypedDict

from app.core.config import AuraConfig


class ShiftResult(TypedDict):
    """Raw signed and effective target-directed shifts."""

    delta_v: float
    delta_a: float
    delta_v_eff: float
    delta_a_eff: float


class RewardBreakdown(TypedDict):
    """Full reward computation output."""

    r_explicit: float
    delta: dict[str, float]
    effective: dict[str, float]
    reward: float
    helped: bool


def compute_explicit_reward(stars: int | None) -> float:
    """Map 1..5 star rating to [0.0, 1.0] per TRD §10.1."""
    if stars is None or isinstance(stars, bool) or not isinstance(stars, int):
        raise ValueError("stars rating must be an integer between 1 and 5")
    if not (1 <= stars <= 5):
        raise ValueError(f"stars rating must be between 1 and 5 (got {stars})")
    return (stars - 1) / 4.0


def compute_shifts(
    pre_va: tuple[float, float],
    post_va: tuple[float, float],
    target_va: tuple[float, float],
) -> ShiftResult:
    """Compute raw signed shifts and effective shifts toward target (TRD §10.2)."""
    pre_v, pre_a = pre_va
    post_v, post_a = post_va
    target_v, target_a = target_va

    delta_v = post_v - pre_v
    delta_a = post_a - pre_a
    delta_v_eff = (abs(target_v - pre_v) - abs(target_v - post_v)) / 2.0
    delta_a_eff = (abs(target_a - pre_a) - abs(target_a - post_a)) / 2.0

    return {
        "delta_v": delta_v,
        "delta_a": delta_a,
        "delta_v_eff": delta_v_eff,
        "delta_a_eff": delta_a_eff,
    }


def compute_reward(
    stars: int | None,
    pre_va: tuple[float, float],
    post_va: tuple[float, float],
    target_va: tuple[float, float],
    config: AuraConfig,
) -> RewardBreakdown:
    """Compute scalar reward R and shift breakdown per TRD §10.1-10.2."""
    r_explicit = compute_explicit_reward(stars)
    shifts = compute_shifts(pre_va, post_va, target_va)

    rw = config.reward
    reward = (
        rw.alpha * r_explicit
        + rw.beta * shifts["delta_v_eff"]
        + rw.gamma * shifts["delta_a_eff"]
    )
    return {
        "r_explicit": r_explicit,
        "delta": {"valence": shifts["delta_v"], "arousal": shifts["delta_a"]},
        "effective": {
            "valence": shifts["delta_v_eff"],
            "arousal": shifts["delta_a_eff"],
        },
        "reward": reward,
        "helped": reward > 0.0,
    }


def update_preferences(
    prefs: Mapping[str, Any],
    reward: float,
    style_cluster: int | str,
    track_id: str,
    track_bpm: float,
    catalog_median_bpm: float,
    config: AuraConfig,
) -> dict[str, Any]:
    """Update user preferences with decaying step, penalty, and cold restart (TRD §10.3)."""
    p_cfg = config.preference
    updated: dict[str, Any] = deepcopy(dict(prefs))

    step = int(updated.get("step", 0))
    eta_t = p_cfg.eta0 * (p_cfg.decay**step)

    affinity: dict[str, float] = {
        str(k): float(v) for k, v in updated.get("affinity", {}).items()
    }
    cluster_key = str(style_cluster)
    current_aff = affinity.get(cluster_key, p_cfg.affinity_init)
    new_aff = max(p_cfg.affinity_min, min(1.0, current_aff + eta_t * reward))
    affinity[cluster_key] = new_aff

    raw_bpm_pref = updated.get("bpm_pref")
    current_bpm = (
        float(catalog_median_bpm) if raw_bpm_pref is None else float(raw_bpm_pref)
    )
    new_bpm = current_bpm + eta_t * reward * (track_bpm - current_bpm)

    track_penalty: dict[str, float] = {
        str(k): float(v) for k, v in updated.get("track_penalty", {}).items()
    }
    if reward < 0.0:
        prev_pen = track_penalty.get(track_id, 0.0)
        track_penalty[track_id] = min(p_cfg.penalty_max, prev_pen + p_cfg.penalty_step)

    recent_rewards: list[float] = [
        float(r) for r in updated.get("recent_rewards", [])
    ]
    recent_rewards.append(float(reward))
    recent_rewards = recent_rewards[-p_cfg.cold_restart_n :]

    cold_restarted = False
    if len(recent_rewards) >= p_cfg.cold_restart_n and all(
        r < 0.0 for r in recent_rewards
    ):
        affinity = {k: p_cfg.affinity_init for k in affinity}
        new_bpm = float(catalog_median_bpm)
        recent_rewards = []
        cold_restarted = True

    updated["affinity"] = affinity
    updated["bpm_pref"] = new_bpm
    updated["track_penalty"] = track_penalty
    updated["recent_rewards"] = recent_rewards
    updated["step"] = step + 1
    updated["cold_restarted"] = cold_restarted
    return updated
