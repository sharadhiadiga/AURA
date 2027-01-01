"""Shared utilities for AURA ML training, evaluation, and calibration scripts."""

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import EXPECTED_LABELS  # noqa: E402
from app.inference.preprocessing import compute_ece  # noqa: E402


def set_seed(seed: int = 42) -> None:
    """Set deterministic seeds for Python, NumPy, and PyTorch (if installed)."""
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


def evaluate_predictions(
    logits: np.ndarray,
    labels: np.ndarray,
    temperature: float = 1.0,
) -> dict[str, Any]:
    """Compute accuracy, macro P/R/F1, confusion matrix, and ECE on real logits."""
    scaled = logits / float(temperature)
    shifted = scaled - np.max(scaled, axis=1, keepdims=True)
    exp = np.exp(shifted)
    probs = exp / np.sum(exp, axis=1, keepdims=True)
    preds = np.argmax(probs, axis=1)

    acc = float(accuracy_score(labels, preds))
    prec, rec, f1, _ = precision_recall_fscore_support(
        labels,
        preds,
        average="macro",
        zero_division=0,
    )
    cm = confusion_matrix(
        labels,
        preds,
        labels=list(range(len(EXPECTED_LABELS))),
    )
    ece = compute_ece(probs, labels)
    return {
        "accuracy": acc,
        "macro_precision": float(prec),
        "macro_recall": float(rec),
        "macro_f1": float(f1),
        "ece": ece,
        "confusion_matrix": cm.tolist(),
    }


def save_validation_logits(
    out_path: Path,
    logits: np.ndarray,
    labels: np.ndarray,
) -> None:
    """Save validation logits and integer labels for temperature calibration."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out_path, logits=logits.astype(np.float32), labels=labels.astype(np.int64))
