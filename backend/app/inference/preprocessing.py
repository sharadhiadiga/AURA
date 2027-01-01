"""Shared label mappings, preprocessing helpers, splitting, and metrics (TRD §4-6)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from app.core.config import EXPECTED_LABELS

LABEL_TO_INDEX: dict[str, int] = {
    label: idx for idx, label in enumerate(EXPECTED_LABELS)
}

# TRD §4.2 AffectNet -> 8-class mapping (calm has no AffectNet examples)
AFFECTNET_TO_8: dict[str, str] = {
    "neutral": "neutral",
    "happy": "happy",
    "sad": "sad",
    "angry": "angry",
    "anger": "angry",
    "fear": "fear",
    "disgust": "disgust",
    "surprise": "surprise",
    "contempt": "disgust",
}

# TRD §4.2 RAVDESS -> 8-class mapping
RAVDESS_TO_8: dict[str, str] = {
    "neutral": "neutral",
    "calm": "calm",
    "happy": "happy",
    "sad": "sad",
    "angry": "angry",
    "fearful": "fear",
    "fear": "fear",
    "disgust": "disgust",
    "surprised": "surprise",
    "surprise": "surprise",
}

# TRD §4.2 IEMOCAP -> 8-class mapping (other labels dropped)
IEMOCAP_TO_8: dict[str, str] = {
    "neutral": "neutral",
    "happy": "happy",
    "excited": "happy",
    "sad": "sad",
    "angry": "angry",
    "frustrated": "angry",
    "fear": "fear",
    "disgust": "disgust",
    "surprise": "surprise",
}

# TRD §4.3 GoEmotions (27 labels + neutral) -> 8-class mapping
GOEMOTIONS_TO_8: dict[str, str] = {
    "admiration": "happy",
    "amusement": "happy",
    "approval": "happy",
    "caring": "happy",
    "desire": "happy",
    "excitement": "happy",
    "gratitude": "happy",
    "joy": "happy",
    "love": "happy",
    "optimism": "happy",
    "pride": "happy",
    "relief": "calm",
    "disappointment": "sad",
    "embarrassment": "sad",
    "grief": "sad",
    "remorse": "sad",
    "sadness": "sad",
    "anger": "angry",
    "annoyance": "angry",
    "disapproval": "angry",
    "fear": "fear",
    "nervousness": "fear",
    "disgust": "disgust",
    "confusion": "surprise",
    "curiosity": "surprise",
    "realization": "surprise",
    "surprise": "surprise",
    "neutral": "neutral",
}

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
SPEECH_SAMPLE_RATE = 16000
SPEECH_DURATION_S = 3
SPEECH_N_MFCC = 40
SPEECH_N_FFT = 1024
SPEECH_HOP_LENGTH = 512
SPEECH_TARGET_FRAMES = 94
TEXT_MAX_LENGTH = 128


def goemotions_soft_target(raw_labels: Sequence[str]) -> np.ndarray | None:
    """Convert GoEmotions multi-labels into a normalized 8-class soft target."""
    counts = np.zeros(len(EXPECTED_LABELS), dtype=np.float32)
    for name in raw_labels:
        mapped = GOEMOTIONS_TO_8.get(name.strip().lower())
        if mapped is not None:
            counts[LABEL_TO_INDEX[mapped]] += 1.0
    total = float(counts.sum())
    if total <= 0.0:
        return None
    return counts / total


def normalize_rgb_image(rgb_uint8: np.ndarray) -> np.ndarray:
    """Normalize a (224, 224, 3) RGB uint8/float image to CHW ImageNet tensor."""
    arr = np.asarray(rgb_uint8, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[2] != 3:
        raise ValueError(f"Expected HxWx3 RGB image, got shape {arr.shape}")
    if arr.max() > 1.0:
        arr = arr / 255.0
    normed = (arr - IMAGENET_MEAN) / IMAGENET_STD
    return np.transpose(normed, (2, 0, 1)).astype(np.float32)


def compute_rms(samples: np.ndarray) -> float:
    """Compute root-mean-square energy of 1D audio samples."""
    arr = np.asarray(samples, dtype=np.float32)
    if arr.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(arr))))


def pad_or_trim_audio(
    samples: np.ndarray,
    target_length: int = SPEECH_SAMPLE_RATE * SPEECH_DURATION_S,
) -> np.ndarray:
    """Pad with zeros or center-trim mono audio to fixed 3 s length."""
    arr = np.asarray(samples, dtype=np.float32).reshape(-1)
    if arr.size == target_length:
        return arr
    if arr.size < target_length:
        padded = np.zeros(target_length, dtype=np.float32)
        padded[: arr.size] = arr
        return padded
    start = (arr.size - target_length) // 2
    return arr[start : start + target_length]


def pad_or_trim_mfcc(
    mfcc: np.ndarray,
    target_frames: int = SPEECH_TARGET_FRAMES,
) -> np.ndarray:
    """Ensure (n_mfcc, frames) matrix has fixed frame count."""
    if mfcc.ndim != 2:
        raise ValueError(f"Expected 2D MFCC array, got shape {mfcc.shape}")
    n_mfcc, frames = mfcc.shape
    if frames == target_frames:
        return mfcc.astype(np.float32)
    if frames < target_frames:
        out = np.zeros((n_mfcc, target_frames), dtype=np.float32)
        out[:, :frames] = mfcc
        return out
    return mfcc[:, :target_frames].astype(np.float32)


def speaker_wise_split(
    speaker_ids: Sequence[str],
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> tuple[list[int], list[int], list[int]]:
    """Split sample indices into disjoint train/val/test sets by speaker_id."""
    if not (0.0 < val_ratio < 1.0 and 0.0 < test_ratio < 1.0 and val_ratio + test_ratio < 1.0):
        raise ValueError("val_ratio and test_ratio must be positive and sum to < 1.0")

    unique_speakers = sorted(set(speaker_ids))
    if len(unique_speakers) < 3:
        raise ValueError("Need at least 3 distinct speakers for train/val/test split")

    rng = np.random.default_rng(seed)
    shuffled = list(rng.permutation(unique_speakers))

    n_total = len(shuffled)
    n_test = max(1, round(n_total * test_ratio))
    n_val = max(1, round(n_total * val_ratio))
    if n_test + n_val >= n_total:
        n_test = 1
        n_val = 1

    test_speakers = set(shuffled[:n_test])
    val_speakers = set(shuffled[n_test : n_test + n_val])

    train_idx: list[int] = []
    val_idx: list[int] = []
    test_idx: list[int] = []
    for idx, spk in enumerate(speaker_ids):
        if spk in test_speakers:
            test_idx.append(idx)
        elif spk in val_speakers:
            val_idx.append(idx)
        else:
            train_idx.append(idx)
    return train_idx, val_idx, test_idx


def compute_ece(
    probs: np.ndarray,
    labels: np.ndarray,
    n_bins: int = 15,
) -> float:
    """Compute Expected Calibration Error (ECE) over predicted probabilities."""
    p = np.asarray(probs, dtype=np.float64)
    y = np.asarray(labels, dtype=np.int64)
    if p.ndim != 2 or y.ndim != 1 or p.shape[0] != y.shape[0] or p.shape[0] == 0:
        raise ValueError("probs must be (N, C) and labels must be (N,) with N > 0")

    confidences = np.max(p, axis=1)
    preds = np.argmax(p, axis=1)
    accuracies = (preds == y).astype(np.float64)

    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = float(len(y))
    for i in range(n_bins):
        low, high = bin_edges[i], bin_edges[i + 1]
        if i == 0:
            mask = (confidences >= low) & (confidences <= high)
        else:
            mask = (confidences > low) & (confidences <= high)
        if np.any(mask):
            bin_acc = float(np.mean(accuracies[mask]))
            bin_conf = float(np.mean(confidences[mask]))
            ece += (float(np.sum(mask)) / n) * abs(bin_acc - bin_conf)
    return ece


def validate_probs_and_confidence(probs: Sequence[float], confidence: float) -> None:
    """Validate 8-class probability distribution and scalar confidence."""
    if len(probs) != len(EXPECTED_LABELS):
        raise ValueError(f"Expected {len(EXPECTED_LABELS)} probs, got {len(probs)}")
    arr = np.asarray(probs, dtype=np.float64)
    if not np.all(np.isfinite(arr)) or np.any(arr < 0.0):
        raise ValueError("Probabilities must be finite and non-negative")
    if abs(float(arr.sum()) - 1.0) > 1e-4:
        raise ValueError(f"Probabilities must sum to 1.0 (got {arr.sum()})")
    if not (0.0 <= confidence <= 1.0):
        raise ValueError(f"Confidence must be in [0, 1] (got {confidence})")


def make_stub_probs(num_classes: int = len(EXPECTED_LABELS)) -> list[float]:
    """Return a uniform 8-class probability vector for explicit dev/test stubs."""
    val = round(1.0 / num_classes, 6)
    probs = [val] * num_classes
    probs[0] = round(probs[0] + (1.0 - sum(probs)), 6)
    return probs


def _unused_placeholder(_: Any = None) -> None:
    return None
