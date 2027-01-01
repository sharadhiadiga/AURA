"""Configuration schema and cached YAML loader for AURA."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

EXPECTED_LABELS: tuple[str, ...] = (
    "neutral",
    "happy",
    "sad",
    "angry",
    "fear",
    "disgust",
    "surprise",
    "calm",
)
EXPECTED_STATES: tuple[str, ...] = ("stress", "calm", "focus", "fatigue")
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.yaml"


class StressStateConfig(BaseModel):
    """Thresholds for Stress state."""

    v_max: float
    a_min: float


class CalmStateConfig(BaseModel):
    """Thresholds for Calm state."""

    v_min: float
    a_min: float
    a_max: float


class FocusStateConfig(BaseModel):
    """Thresholds for Focus state."""

    v_min: float
    a_min: float


class FatigueStateConfig(BaseModel):
    """Thresholds for Fatigue state."""

    a_max: float


class StatesConfig(BaseModel):
    """Threshold definitions for all four affective states."""

    stress: StressStateConfig
    calm: CalmStateConfig
    focus: FocusStateConfig
    fatigue: FatigueStateConfig


class ConfidenceGateConfig(BaseModel):
    """Confidence gate bounds, default value, and PRD §6.5 calibration rules."""

    default: float = Field(ge=0.0, le=1.0)
    min: float = Field(ge=0.0, le=1.0)
    max: float = Field(ge=0.0, le=1.0)
    calibration_min_events: int = Field(default=10, ge=1)
    ambiguous_rate_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    disagreement_threshold: float = Field(default=0.4, ge=0.0, le=1.0)
    adjust_step: float = Field(default=0.05, gt=0.0, le=0.5)

    @model_validator(mode="after")
    def validate_bounds(self) -> ConfidenceGateConfig:
        if not (self.min <= self.default <= self.max):
            raise ValueError(
                f"confidence_gate must satisfy min <= default <= max "
                f"(got min={self.min}, default={self.default}, max={self.max})"
            )
        return self


class RewardConfig(BaseModel):
    """Reward weights (alpha + beta + gamma == 1)."""

    alpha: float = Field(ge=0.0, le=1.0)
    beta: float = Field(ge=0.0, le=1.0)
    gamma: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_sum(self) -> RewardConfig:
        total = self.alpha + self.beta + self.gamma
        if abs(total - 1.0) > 1e-6:
            raise ValueError(
                f"reward weights alpha + beta + gamma must sum to 1.0 (got {total})"
            )
        return self


class PreferenceConfig(BaseModel):
    """Preference update and cold-restart hyperparameters."""

    eta0: float = Field(gt=0.0)
    decay: float = Field(gt=0.0, le=1.0)
    affinity_init: float = Field(ge=0.0, le=1.0)
    affinity_min: float = Field(ge=0.0, le=1.0)
    penalty_step: float = Field(ge=0.0, le=1.0)
    penalty_max: float = Field(ge=0.0, le=1.0)
    cold_restart_n: int = Field(ge=1)
    bpm_tol: float = Field(gt=0.0)


class RecommendConfig(BaseModel):
    """Music recommendation retrieval and diversity settings."""

    knn_k: int = Field(ge=1)
    top_n: int = Field(ge=1)
    recent_exclude: int = Field(ge=0)


class LimitsConfig(BaseModel):
    """Input payload and concurrency limits for check-in."""

    max_frames: int = Field(ge=1)
    max_audio_s: int = Field(ge=1)
    max_text_chars: int = Field(ge=1)
    max_frame_bytes: int = Field(default=200 * 1024, ge=1)
    max_audio_bytes: int = Field(default=200 * 1024, ge=1)
    max_checkin_bytes: int = Field(default=2 * 1024 * 1024, ge=1)
    max_field_bytes: int = Field(default=16 * 1024, ge=1)
    max_concurrent_inference: int = Field(default=2, ge=1, le=16)


class PersistentNegativeConfig(BaseModel):
    """Persistent negative pattern detection rule."""

    days: int = Field(ge=1)
    min_checkins: int = Field(ge=1)
    frac_neg_v: float = Field(ge=0.0, le=1.0)
    mean_v: float = Field(ge=-1.0, le=1.0)
    cooldown_days: int = Field(ge=0)


class SafetyConfig(BaseModel):
    """Safety rules and region-configurable support resources."""

    persistent_negative: PersistentNegativeConfig
    crisis_keywords_file: str = Field(min_length=1)
    resources: dict[str, list[str]]

    @model_validator(mode="after")
    def validate_resources(self) -> SafetyConfig:
        if "GLOBAL" not in self.resources or not self.resources["GLOBAL"]:
            raise ValueError("safety.resources must include a non-empty 'GLOBAL' list")
        return self


class TrendConfig(BaseModel):
    """Stretch LSTM trend predictor settings."""

    window_k: int = Field(ge=1)
    hidden: int = Field(ge=1)
    trigger_p: float = Field(ge=0.0, le=1.0)
    cooldown_hours: int = Field(ge=0)


class AuraConfig(BaseModel):
    """Root configuration model matching backend/config.yaml."""

    labels: list[str]
    va_prototypes: dict[str, tuple[float, float]]
    states: StatesConfig
    centroids: dict[str, tuple[float, float]]
    targets: dict[str, Literal["calm", "focus", "maintain"]]
    confidence_gate: ConfidenceGateConfig
    reward: RewardConfig
    preference: PreferenceConfig
    recommend: RecommendConfig
    limits: LimitsConfig
    safety: SafetyConfig
    trend: TrendConfig

    @model_validator(mode="after")
    def validate_domain_invariants(self) -> AuraConfig:
        if tuple(self.labels) != EXPECTED_LABELS:
            raise ValueError(
                f"labels must match TRD §4.1 order {list(EXPECTED_LABELS)} "
                f"(got {self.labels})"
            )

        for label in self.labels:
            if label not in self.va_prototypes:
                raise ValueError(f"va_prototypes missing label '{label}'")
            v, a = self.va_prototypes[label]
            if not (-1.0 <= v <= 1.0 and -1.0 <= a <= 1.0):
                raise ValueError(
                    f"va_prototypes['{label}'] values must be in [-1, 1] (got {(v, a)})"
                )

        for state in EXPECTED_STATES:
            if state not in self.centroids:
                raise ValueError(f"centroids missing state '{state}'")
            v, a = self.centroids[state]
            if not (-1.0 <= v <= 1.0 and -1.0 <= a <= 1.0):
                raise ValueError(
                    f"centroids['{state}'] values must be in [-1, 1] (got {(v, a)})"
                )
            if state not in self.targets:
                raise ValueError(f"targets missing state '{state}'")

        return self


def load_config(config_path: str | Path | None = None) -> AuraConfig:
    """Load and validate AURA configuration from YAML."""
    if config_path is None:
        env_path = os.getenv("AURA_CONFIG_PATH")
        path = Path(env_path) if env_path else DEFAULT_CONFIG_PATH
    else:
        path = Path(config_path)

    if not path.is_file():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)

    if not isinstance(raw, dict):
        raise ValueError(f"Config file must contain a YAML mapping: {path}")

    return AuraConfig.model_validate(raw)


@lru_cache(maxsize=1)
def get_config(config_path: str | None = None) -> AuraConfig:
    """Return a cached, validated AuraConfig instance."""
    return load_config(config_path)
