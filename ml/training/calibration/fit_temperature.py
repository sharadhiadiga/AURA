"""Fit per-modality temperature scaling on validation logits (TRD §6)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize_scalar

ML_TRAINING_DIR = Path(__file__).resolve().parents[1]
if str(ML_TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(ML_TRAINING_DIR))

from common import REPO_ROOT, evaluate_predictions  # noqa: E402


def fit_temperature_from_logits(
    val_logits: np.ndarray,
    val_labels: np.ndarray,
) -> tuple[float, float, float]:
    """Fit scalar T > 0 minimizing validation NLL; return (T, ece_before, ece_after)."""
    logits = np.asarray(val_logits, dtype=np.float64)
    labels = np.asarray(val_labels, dtype=np.int64)
    if logits.ndim != 2 or labels.ndim != 1 or logits.shape[0] != labels.shape[0] or logits.shape[0] == 0:
        raise ValueError("val_logits must be (N, C) and val_labels must be (N,) with N > 0")

    before = evaluate_predictions(logits, labels, temperature=1.0)["ece"]

    def _nll(temp: float) -> float:
        scaled = logits / temp
        shifted = scaled - np.max(scaled, axis=1, keepdims=True)
        log_probs = shifted - np.log(np.sum(np.exp(shifted), axis=1, keepdims=True))
        return float(-np.mean(log_probs[np.arange(len(labels)), labels]))

    res = minimize_scalar(_nll, bounds=(0.1, 10.0), method="bounded")
    best_t = float(res.x)
    after = evaluate_predictions(logits, labels, temperature=best_t)["ece"]
    return round(best_t, 4), before, after


def fit_all_modalities(
    logits_dir: Path,
    out_path: Path,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fit calibration temperatures from *_val_logits.npz and write calibration.json."""
    temperatures: dict[str, float] = {}
    report: dict[str, dict[str, float]] = {}

    if dry_run:
        rng = np.random.default_rng(42)
        for mod in ("face", "speech", "text"):
            logits = rng.normal(0.0, 2.5, size=(32, 8))
            labels = rng.integers(0, 8, size=(32,))
            t, ece_before, ece_after = fit_temperature_from_logits(logits, labels)
            temperatures[mod] = t
            report[mod] = {"T": t, "ece_before": ece_before, "ece_after": ece_after}
        return {"temperatures": temperatures, "report": report}

    for mod in ("face", "speech", "text"):
        npz_path = logits_dir / f"{mod}_val_logits.npz"
        if not npz_path.is_file():
            continue
        data = np.load(npz_path)
        t, ece_before, ece_after = fit_temperature_from_logits(
            data["logits"],
            data["labels"],
        )
        temperatures[mod] = t
        report[mod] = {"T": t, "ece_before": ece_before, "ece_after": ece_after}

    if not temperatures:
        raise FileNotFoundError(
            f"No *_val_logits.npz files found in {logits_dir}"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(temperatures, indent=2), encoding="utf-8")
    return {"temperatures": temperatures, "report": report}


def main() -> None:
    parser = argparse.ArgumentParser(description="Fit validation temperature scaling")
    parser.add_argument("--logits-dir", type=Path, default=REPO_ROOT / "ml/artifacts")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "ml/artifacts/calibration.json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = fit_all_modalities(args.logits_dir, args.out, dry_run=args.dry_run)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
