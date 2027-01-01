"""Tests for AURA configuration loading and validation."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.core.config import EXPECTED_LABELS, AuraConfig, get_config, load_config

CONFIG_FILE = Path(__file__).resolve().parents[1] / "config.yaml"


def test_config_loads_successfully() -> None:
    get_config.cache_clear()
    cfg = get_config()
    assert isinstance(cfg, AuraConfig)
    assert cfg.confidence_gate.default == pytest.approx(0.6)
    assert cfg.limits.max_frames == 6
    assert cfg.limits.max_audio_s == 3
    assert cfg.limits.max_text_chars == 2000


def test_get_config_is_cached() -> None:
    get_config.cache_clear()
    first = get_config()
    second = get_config()
    assert first is second


def test_labels_match_trd_order() -> None:
    cfg = load_config(CONFIG_FILE)
    assert len(cfg.labels) == 8
    assert tuple(cfg.labels) == EXPECTED_LABELS
    assert cfg.labels == [
        "neutral",
        "happy",
        "sad",
        "angry",
        "fear",
        "disgust",
        "surprise",
        "calm",
    ]


def test_reward_weights_sum_to_one() -> None:
    cfg = load_config(CONFIG_FILE)
    total = cfg.reward.alpha + cfg.reward.beta + cfg.reward.gamma
    assert total == pytest.approx(1.0, abs=1e-6)


def test_bad_label_order_raises_clear_error(tmp_path: Path) -> None:
    raw = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    raw["labels"] = list(reversed(raw["labels"]))
    bad_file = tmp_path / "bad_labels.yaml"
    bad_file.write_text(yaml.safe_dump(raw), encoding="utf-8")

    with pytest.raises(ValidationError, match="TRD §4.1"):
        load_config(bad_file)


def test_bad_reward_sum_raises_clear_error(tmp_path: Path) -> None:
    raw = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    raw["reward"] = {"alpha": 0.5, "beta": 0.5, "gamma": 0.5}
    bad_file = tmp_path / "bad_reward.yaml"
    bad_file.write_text(yaml.safe_dump(raw), encoding="utf-8")

    with pytest.raises(ValidationError, match="must sum to 1.0"):
        load_config(bad_file)


def test_missing_config_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Config file not found"):
        load_config(tmp_path / "does_not_exist.yaml")
