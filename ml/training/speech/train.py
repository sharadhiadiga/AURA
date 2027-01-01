"""Speech emotion training script (CNN-BiLSTM on RAVDESS/IEMOCAP, TRD §5.2)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np

ML_TRAINING_DIR = Path(__file__).resolve().parents[1]
if str(ML_TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(ML_TRAINING_DIR))

from common import (  # noqa: E402
    REPO_ROOT,
    evaluate_predictions,
    save_validation_logits,
    set_seed,
)

from app.core.config import EXPECTED_LABELS  # noqa: E402
from app.inference.models_nn import (  # noqa: E402
    MissingMLDependencyError,
    build_speech_cnn_bilstm,
)
from app.inference.preprocessing import (  # noqa: E402
    LABEL_TO_INDEX,
    RAVDESS_TO_8,
    SPEECH_HOP_LENGTH,
    SPEECH_N_FFT,
    SPEECH_N_MFCC,
    SPEECH_SAMPLE_RATE,
    SPEECH_TARGET_FRAMES,
    pad_or_trim_audio,
    pad_or_trim_mfcc,
    speaker_wise_split,
)

_RAVDESS_CODE_TO_EMOTION = {
    "01": "neutral",
    "02": "calm",
    "03": "happy",
    "04": "sad",
    "05": "angry",
    "06": "fearful",
    "07": "disgust",
    "08": "surprised",
}


def scan_ravdess(data_dir: Path) -> tuple[list[Path], list[int], list[str]]:
    """Scan RAVDESS Actor_* directories for WAV clips, labels, and speaker IDs."""
    if not data_dir.is_dir():
        raise FileNotFoundError(f"Speech data directory not found: {data_dir}")

    paths: list[Path] = []
    labels: list[int] = []
    speakers: list[str] = []
    for wav in sorted(data_dir.rglob("*.wav")):
        parts = wav.stem.split("-")
        if len(parts) < 7:
            continue
        emo_name = _RAVDESS_CODE_TO_EMOTION.get(parts[2])
        mapped = RAVDESS_TO_8.get(emo_name or "")
        if mapped is None:
            continue
        paths.append(wav)
        labels.append(LABEL_TO_INDEX[mapped])
        speakers.append(f"actor_{parts[6]}")
    return paths, labels, speakers


def train_speech(
    *,
    data_dir: Path,
    out_path: Path,
    logits_out: Path,
    epochs: int = 30,
    batch_size: int = 32,
    lr: float = 5e-4,
    seed: int = 42,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Train SpeechCNNBiLSTM with speaker-wise splits and save best checkpoint."""
    set_seed(seed)
    try:
        import torch
        import torch.nn as nn
        from torch.utils.data import DataLoader, TensorDataset
    except ImportError as exc:
        raise MissingMLDependencyError(
            "PyTorch is required to run speech/train.py"
        ) from exc

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    if dry_run:
        rng = np.random.default_rng(seed)
        x = torch.from_numpy(
            rng.normal(0.0, 1.0, size=(8, SPEECH_N_MFCC, SPEECH_TARGET_FRAMES)).astype(np.float32)
        )
        y = torch.from_numpy(rng.integers(0, len(EXPECTED_LABELS), size=(8,)).astype(np.int64))
        train_loader = DataLoader(TensorDataset(x[:5], y[:5]), batch_size=2, shuffle=True)
        val_loader = DataLoader(TensorDataset(x[5:7], y[5:7]), batch_size=2)
        test_loader = DataLoader(TensorDataset(x[7:], y[7:]), batch_size=1)
        epochs = 1
    else:
        import librosa

        paths, labels, speakers = scan_ravdess(data_dir)
        train_idx, val_idx, test_idx = speaker_wise_split(speakers, seed=seed)

        def _extract_split(indices: list[int], augment: bool) -> DataLoader:
            feats, ys = [], []
            rng = np.random.default_rng(seed)
            for idx in indices:
                y_wav, _ = librosa.load(str(paths[idx]), sr=SPEECH_SAMPLE_RATE, mono=True)
                fixed = pad_or_trim_audio(y_wav)
                if augment:
                    snr_db = rng.uniform(5.0, 20.0)
                    sig_pow = float(np.mean(fixed**2)) + 1e-12
                    noise_pow = sig_pow / (10.0 ** (snr_db / 10.0))
                    fixed = fixed + rng.normal(0.0, np.sqrt(noise_pow), size=fixed.shape).astype(np.float32)
                mfcc = librosa.feature.mfcc(
                    y=fixed,
                    sr=SPEECH_SAMPLE_RATE,
                    n_mfcc=SPEECH_N_MFCC,
                    n_fft=SPEECH_N_FFT,
                    hop_length=SPEECH_HOP_LENGTH,
                )
                feats.append(pad_or_trim_mfcc(mfcc))
                ys.append(labels[idx])
            ds = TensorDataset(
                torch.from_numpy(np.stack(feats)),
                torch.tensor(ys, dtype=torch.long),
            )
            return DataLoader(ds, batch_size=batch_size, shuffle=augment)

        train_loader = _extract_split(train_idx, augment=True)
        val_loader = _extract_split(val_idx, augment=False)
        test_loader = _extract_split(test_idx, augment=False)

    model = build_speech_cnn_bilstm().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    ce_loss = nn.CrossEntropyLoss()

    best_val_loss = float("inf")
    best_val_logits = np.empty((0, len(EXPECTED_LABELS)), dtype=np.float32)
    best_val_labels = np.empty((0,), dtype=np.int64)

    for _epoch in range(epochs):
        model.train()
        for bx, by in train_loader:
            bx, by = bx.to(device), by.to(device)
            optimizer.zero_grad()
            logits = model(bx)
            loss = ce_loss(logits, by)
            loss.backward()
            optimizer.step()

        model.eval()
        val_loss = 0.0
        val_logits_list, val_labels_list = [], []
        with torch.no_grad():
            for bx, by in val_loader:
                bx, by = bx.to(device), by.to(device)
                logits = model(bx)
                loss = ce_loss(logits, by)
                val_loss += float(loss.item()) * len(by)
                val_logits_list.append(logits.cpu().numpy())
                val_labels_list.append(by.cpu().numpy())

        val_loss /= max(1, sum(len(lbl) for lbl in val_labels_list))
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_val_logits = np.vstack(val_logits_list)
            best_val_labels = np.concatenate(val_labels_list)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            torch.save(model.state_dict(), out_path)

    save_validation_logits(logits_out, best_val_logits, best_val_labels)

    model.load_state_dict(torch.load(out_path, map_location=device, weights_only=True))
    model.eval()
    test_logits_list, test_labels_list = [], []
    with torch.no_grad():
        for bx, by in test_loader:
            logits = model(bx.to(device))
            test_logits_list.append(logits.cpu().numpy())
            test_labels_list.append(by.numpy())

    metrics = evaluate_predictions(
        np.vstack(test_logits_list),
        np.concatenate(test_labels_list),
    )
    return {"best_val_loss": best_val_loss, "test_metrics": metrics}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train SpeechCNNBiLSTM on RAVDESS")
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "ml/data/speech/ravdess")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "ml/artifacts/speech_cnn_bilstm.pt")
    parser.add_argument("--logits-out", type=Path, default=REPO_ROOT / "ml/artifacts/speech_val_logits.npz")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=5e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = train_speech(
        data_dir=args.data_dir,
        out_path=args.out,
        logits_out=args.logits_out,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        seed=args.seed,
        dry_run=args.dry_run,
    )
    print(result)


if __name__ == "__main__":
    main()
