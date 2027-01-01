"""Face emotion + V-A training script (ResNet-50 on AffectNet, TRD §5.1)."""

from __future__ import annotations

import argparse
import csv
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
    build_face_resnet50,
)
from app.inference.preprocessing import (  # noqa: E402
    AFFECTNET_TO_8,
    LABEL_TO_INDEX,
    normalize_rgb_image,
)


def load_affectnet_manifest(csv_path: Path, data_dir: Path) -> list[dict[str, Any]]:
    """Load AffectNet/FERPlus CSV rows mapped to the shared 8-class space."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"Face manifest CSV not found: {csv_path}")

    samples: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            raw_label = (row.get("label") or "").strip().lower()
            mapped = AFFECTNET_TO_8.get(raw_label)
            if mapped is None:
                continue
            img_path = data_dir / row["path"]
            if not img_path.is_file():
                continue
            v_raw = row.get("valence")
            a_raw = row.get("arousal")
            has_va = bool(v_raw and a_raw)
            samples.append(
                {
                    "path": img_path,
                    "label": LABEL_TO_INDEX[mapped],
                    "va": [float(v_raw), float(a_raw)] if has_va else [0.0, 0.0],
                    "has_va": has_va,
                }
            )
    return samples


def train_face(
    *,
    data_dir: Path,
    out_path: Path,
    logits_out: Path,
    epochs: int = 30,
    batch_size: int = 64,
    lr: float = 1e-4,
    seed: int = 42,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Train FaceResNet50 with CE + 0.5*MSE V-A loss and save best checkpoint."""
    set_seed(seed)
    try:
        import torch
        import torch.nn as nn
        from torch.utils.data import DataLoader, TensorDataset
    except ImportError as exc:
        raise MissingMLDependencyError(
            "PyTorch is required to run face/train.py"
        ) from exc

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    if dry_run:
        rng = np.random.default_rng(seed)
        x = torch.from_numpy(rng.normal(0.0, 1.0, size=(8, 3, 224, 224)).astype(np.float32))
        y = torch.from_numpy(rng.integers(0, len(EXPECTED_LABELS), size=(8,)).astype(np.int64))
        va = torch.from_numpy(rng.uniform(-1.0, 1.0, size=(8, 2)).astype(np.float32))
        train_loader = DataLoader(TensorDataset(x[:6], y[:6], va[:6]), batch_size=2, shuffle=True)
        val_loader = DataLoader(TensorDataset(x[6:], y[6:], va[6:]), batch_size=2)
        test_loader = val_loader
        epochs = 1
        model = build_face_resnet50(pretrained=False).to(device)
    else:
        import cv2
        from sklearn.model_selection import train_test_split

        manifest = load_affectnet_manifest(data_dir / "labels.csv", data_dir)
        if len(manifest) < 10:
            raise ValueError("Need at least 10 valid face samples to split train/val/test")

        idx = np.arange(len(manifest))
        labels_arr = np.array([m["label"] for m in manifest])
        train_idx, temp_idx = train_test_split(
            idx, test_size=0.3, random_state=seed, stratify=labels_arr
        )
        val_idx, test_idx = train_test_split(
            temp_idx, test_size=0.5, random_state=seed, stratify=labels_arr[temp_idx]
        )

        def _make_loader(indices: np.ndarray, shuffle: bool) -> DataLoader:
            imgs, ys, vas = [], [], []
            for i in indices:
                item = manifest[int(i)]
                bgr = cv2.imread(str(item["path"]))
                rgb = cv2.cvtColor(cv2.resize(bgr, (224, 224)), cv2.COLOR_BGR2RGB)
                imgs.append(normalize_rgb_image(rgb))
                ys.append(item["label"])
                vas.append(item["va"])
            ds = TensorDataset(
                torch.from_numpy(np.stack(imgs)),
                torch.tensor(ys, dtype=torch.long),
                torch.tensor(vas, dtype=torch.float32),
            )
            return DataLoader(ds, batch_size=batch_size, shuffle=shuffle)

        train_loader = _make_loader(train_idx, True)
        val_loader = _make_loader(val_idx, False)
        test_loader = _make_loader(test_idx, False)
        model = build_face_resnet50(pretrained=True).to(device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, epochs))
    ce_loss = nn.CrossEntropyLoss()
    mse_loss = nn.MSELoss()

    best_val_loss = float("inf")
    best_val_logits = np.empty((0, len(EXPECTED_LABELS)), dtype=np.float32)
    best_val_labels = np.empty((0,), dtype=np.int64)

    for _epoch in range(epochs):
        model.train()
        for bx, by, bva in train_loader:
            bx, by, bva = bx.to(device), by.to(device), bva.to(device)
            optimizer.zero_grad()
            logits, pred_va = model(bx)
            loss = ce_loss(logits, by) + 0.5 * mse_loss(pred_va, bva)
            loss.backward()
            optimizer.step()
        scheduler.step()

        model.eval()
        val_loss = 0.0
        val_logits_list, val_labels_list = [], []
        with torch.no_grad():
            for bx, by, bva in val_loader:
                bx, by, bva = bx.to(device), by.to(device), bva.to(device)
                logits, pred_va = model(bx)
                loss = ce_loss(logits, by) + 0.5 * mse_loss(pred_va, bva)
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
        for bx, by, _ in test_loader:
            logits, _ = model(bx.to(device))
            test_logits_list.append(logits.cpu().numpy())
            test_labels_list.append(by.numpy())

    metrics = evaluate_predictions(
        np.vstack(test_logits_list),
        np.concatenate(test_labels_list),
    )
    return {"best_val_loss": best_val_loss, "test_metrics": metrics}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train FaceResNet50 on AffectNet")
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "ml/data/face")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "ml/artifacts/face_resnet50.pt")
    parser.add_argument("--logits-out", type=Path, default=REPO_ROOT / "ml/artifacts/face_val_logits.npz")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = train_face(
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
