"""Unit tests for dynamic weighted fusion (TRD §7, §17.1)."""

from __future__ import annotations

import pytest

from app.inference.base import ModalityResult
from app.services.fusion import NoModalitiesError, compute_state_confidence, fuse


def _make_result(probs: list[float], confidence: float) -> ModalityResult:
    return {"probs": probs, "confidence": confidence, "extra": {}}


def test_weights_sum_to_one() -> None:
    results = {
        "face": _make_result([0.1, 0.1, 0.1, 0.5, 0.1, 0.05, 0.05, 0.0], 0.5),
        "speech": _make_result([0.2, 0.1, 0.1, 0.3, 0.1, 0.1, 0.05, 0.05], 0.3),
        "text": _make_result([0.05, 0.05, 0.1, 0.6, 0.1, 0.05, 0.05, 0.0], 0.6),
    }
    e_fused, weights = fuse(results)
    assert sum(weights.values()) == pytest.approx(1.0, abs=1e-6)
    assert sum(e_fused) == pytest.approx(1.0, abs=1e-6)
    assert weights["face"] == pytest.approx(0.5 / 1.4, abs=1e-6)
    assert weights["speech"] == pytest.approx(0.3 / 1.4, abs=1e-6)
    assert weights["text"] == pytest.approx(0.6 / 1.4, abs=1e-6)


def test_single_active_modality_gets_weight_one() -> None:
    probs = [0.0, 0.8, 0.0, 0.0, 0.0, 0.0, 0.0, 0.2]
    results = {
        "face": None,
        "speech": None,
        "text": _make_result(probs, 0.8),
    }
    e_fused, weights = fuse(results)
    assert weights == {"face": 0.0, "speech": 0.0, "text": 1.0}
    assert e_fused == pytest.approx(probs, abs=1e-6)


def test_absent_modality_weight_zero_and_others_renormalized() -> None:
    results = {
        "face": _make_result([0.1, 0.7, 0.0, 0.0, 0.0, 0.0, 0.1, 0.1], 0.7),
        "speech": None,
        "text": _make_result([0.2, 0.3, 0.0, 0.0, 0.0, 0.0, 0.2, 0.3], 0.3),
    }
    _, weights = fuse(results)
    assert weights["speech"] == 0.0
    assert weights["face"] == pytest.approx(0.7, abs=1e-6)
    assert weights["text"] == pytest.approx(0.3, abs=1e-6)
    assert sum(weights.values()) == pytest.approx(1.0, abs=1e-6)


def test_equal_confidences_give_equal_weights() -> None:
    results = {
        "face": _make_result([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.5),
        "speech": _make_result([0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.5),
        "text": _make_result([0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.5),
    }
    e_fused, weights = fuse(results)
    assert weights["face"] == pytest.approx(1 / 3, abs=1e-6)
    assert weights["speech"] == pytest.approx(1 / 3, abs=1e-6)
    assert weights["text"] == pytest.approx(1 / 3, abs=1e-6)
    assert e_fused[:3] == pytest.approx([1 / 3, 1 / 3, 1 / 3], abs=1e-6)


def test_empty_modalities_raises_no_modalities() -> None:
    with pytest.raises(NoModalitiesError, match="no_modalities"):
        fuse({})

    with pytest.raises(NoModalitiesError, match="no_modalities"):
        fuse({"face": None, "speech": None, "text": None})


def test_zero_confidence_falls_back_to_uniform_weights() -> None:
    results = {
        "face": _make_result([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.0),
        "speech": None,
        "text": _make_result([0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.0),
    }
    e_fused, weights = fuse(results)
    assert weights == {"face": 0.5, "speech": 0.0, "text": 0.5}
    assert e_fused[:2] == pytest.approx([0.5, 0.5], abs=1e-6)


def test_compute_state_confidence() -> None:
    results = {
        "face": _make_result([0.125] * 8, 0.4),
        "speech": None,
        "text": _make_result([0.125] * 8, 0.8),
    }
    _, weights = fuse(results)
    state_conf = compute_state_confidence(results, weights)
    expected = (0.4 / 1.2) * 0.4 + (0.8 / 1.2) * 0.8
    assert state_conf == pytest.approx(expected, abs=1e-6)


def test_invalid_probs_length_or_negative_confidence_raises() -> None:
    with pytest.raises(ValueError, match="probs length"):
        fuse({"face": _make_result([0.5, 0.5], 0.5)})

    with pytest.raises(ValueError, match="non-negative"):
        fuse({"face": _make_result([0.125] * 8, -0.1)})
