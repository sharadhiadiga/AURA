"""Temperature scaling calibration loader and inference helper (TRD §6)."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from pathlib import Path

import numpy as np

DEFAULT_CALIBRATION_PATH = (
    Path(__file__).resolve().parents[3] / "ml" / "artifacts" / "calibration.json"
)


def apply_temperature_scaling(
    logits: Sequence[float] | np.ndarray,
    temperature: float = 1.0,
) -> tuple[list[float], float]:
    """Compute calibrated softmax(logits / T) and confidence = max(probs)."""
    if not math.isfinite(temperature) or temperature <= 0.0:
        raise ValueError(f"Temperature must be finite and > 0 (got {temperature})")

    arr = np.asarray(logits, dtype=np.float64)
    if arr.ndim != 1 or arr.size == 0 or not np.all(np.isfinite(arr)):
        raise ValueError("Logits must be a non-empty finite 1D array")

    scaled = arr / float(temperature)
    shifted = scaled - np.max(scaled)
    exp = np.exp(shifted)
    probs = exp / np.sum(exp)
    probs_list = [float(x) for x in probs]
    confidence = float(np.max(probs))
    return probs_list, confidence


def load_calibration(path: str | Path | None = None) -> dict[str, float]:
    """Load per-modality calibration temperatures from calibration.json."""
    target = Path(path) if path is not None else DEFAULT_CALIBRATION_PATH
    if not target.is_file():
        return {}

    raw = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Calibration file must contain a JSON object: {target}")

    temps: dict[str, float] = {}
    for modality, val in raw.items():
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            raise ValueError(f"Invalid temperature for '{modality}': {val}")
        t = float(val)
        if not math.isfinite(t) or t <= 0.0:
            raise ValueError(f"Temperature for '{modality}' must be > 0 (got {t})")
        temps[str(modality)] = t
    return temps
