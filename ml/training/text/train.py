"""Text emotion training script (DistilBERT on GoEmotions 27->8 soft targets, TRD §5.3)."""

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
from app.inference.models_nn import MissingMLDependencyError  # noqa: E402
from app.inference.preprocessing import (  # noqa: E402
    TEXT_MAX_LENGTH,
    goemotions_soft_target,
)


def train_text(
    *,
    out_dir: Path,
    logits_out: Path,
    epochs: int = 10,
    batch_size: int = 32,
    lr: float = 2e-5,
    seed: int = 42,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fine-tune DistilBERT on GoEmotions with soft-label cross-entropy."""
    set_seed(seed)
    try:
        import torch
        import torch.nn.functional as F
        from torch.utils.data import DataLoader, TensorDataset
        from transformers import (
            AutoConfig,
            AutoModelForSequenceClassification,
            AutoTokenizer,
        )
    except ImportError as exc:
        raise MissingMLDependencyError(
            "torch and transformers are required to run text/train.py"
        ) from exc

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    if dry_run:
        rng = np.random.default_rng(seed)
        input_ids = torch.from_numpy(rng.integers(0, 100, size=(8, 16)).astype(np.int64))
        attn_mask = torch.ones_like(input_ids)
        targets = np.zeros((8, len(EXPECTED_LABELS)), dtype=np.float32)
        for i in range(8):
            targets[i, i % len(EXPECTED_LABELS)] = 1.0
        y_soft = torch.from_numpy(targets)
        train_loader = DataLoader(TensorDataset(input_ids[:5], attn_mask[:5], y_soft[:5]), batch_size=2, shuffle=True)
        val_loader = DataLoader(TensorDataset(input_ids[5:7], attn_mask[5:7], y_soft[5:7]), batch_size=2)
        test_loader = DataLoader(TensorDataset(input_ids[7:], attn_mask[7:], y_soft[7:]), batch_size=1)

        cfg = AutoConfig.from_pretrained("distilbert-base-uncased", num_labels=len(EXPECTED_LABELS))
        model = AutoModelForSequenceClassification.from_config(cfg).to(device)
        tokenizer = None
        epochs = 1
    else:
        from datasets import load_dataset

        ds = load_dataset("google-research-datasets/go_emotions", "simplified")
        label_names = ds["train"].features["labels"].feature.names
        tokenizer = AutoTokenizer.from_pretrained("distilbert-base-uncased")
        model = AutoModelForSequenceClassification.from_pretrained(
            "distilbert-base-uncased",
            num_labels=len(EXPECTED_LABELS),
        ).to(device)

        def _encode_split(split_name: str, shuffle: bool) -> DataLoader:
            texts, soft_targets = [], []
            for item in ds[split_name]:
                raw = [label_names[idx] for idx in item["labels"]]
                soft = goemotions_soft_target(raw)
                if soft is not None:
                    texts.append(item["text"])
                    soft_targets.append(soft)
            enc = tokenizer(
                texts,
                truncation=True,
                padding="max_length",
                max_length=TEXT_MAX_LENGTH,
                return_tensors="pt",
            )
            tds = TensorDataset(
                enc["input_ids"],
                enc["attention_mask"],
                torch.from_numpy(np.stack(soft_targets)),
            )
            return DataLoader(tds, batch_size=batch_size, shuffle=shuffle)

        train_loader = _encode_split("train", True)
        val_loader = _encode_split("validation", False)
        test_loader = _encode_split("test", False)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)

    def _soft_ce(logits: Any, soft_targets: Any) -> Any:
        log_probs = F.log_softmax(logits, dim=-1)
        return -(soft_targets * log_probs).sum(dim=-1).mean()

    best_val_loss = float("inf")
    best_val_logits = np.empty((0, len(EXPECTED_LABELS)), dtype=np.float32)
    best_val_labels = np.empty((0,), dtype=np.int64)

    for _epoch in range(epochs):
        model.train()
        for ids, mask, y_soft in train_loader:
            ids, mask, y_soft = ids.to(device), mask.to(device), y_soft.to(device)
            optimizer.zero_grad()
            logits = model(input_ids=ids, attention_mask=mask).logits
            loss = _soft_ce(logits, y_soft)
            loss.backward()
            optimizer.step()

        model.eval()
        val_loss = 0.0
        val_logits_list, val_labels_list = [], []
        with torch.no_grad():
            for ids, mask, y_soft in val_loader:
                ids, mask, y_soft = ids.to(device), mask.to(device), y_soft.to(device)
                logits = model(input_ids=ids, attention_mask=mask).logits
                loss = _soft_ce(logits, y_soft)
                val_loss += float(loss.item()) * len(y_soft)
                val_logits_list.append(logits.cpu().numpy())
                val_labels_list.append(torch.argmax(y_soft, dim=-1).cpu().numpy())

        val_loss /= max(1, sum(len(lbl) for lbl in val_labels_list))
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_val_logits = np.vstack(val_logits_list)
            best_val_labels = np.concatenate(val_labels_list)
            out_dir.mkdir(parents=True, exist_ok=True)
            model.save_pretrained(out_dir)
            if tokenizer is not None:
                tokenizer.save_pretrained(out_dir)

    save_validation_logits(logits_out, best_val_logits, best_val_labels)

    best_model = AutoModelForSequenceClassification.from_pretrained(out_dir).to(device)
    best_model.eval()
    test_logits_list, test_labels_list = [], []
    with torch.no_grad():
        for ids, mask, y_soft in test_loader:
            logits = best_model(input_ids=ids.to(device), attention_mask=mask.to(device)).logits
            test_logits_list.append(logits.cpu().numpy())
            test_labels_list.append(torch.argmax(y_soft, dim=-1).numpy())

    metrics = evaluate_predictions(
        np.vstack(test_logits_list),
        np.concatenate(test_labels_list),
    )
    return {"best_val_loss": best_val_loss, "test_metrics": metrics}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train DistilBERT on GoEmotions")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "ml/artifacts/text_distilbert")
    parser.add_argument("--logits-out", type=Path, default=REPO_ROOT / "ml/artifacts/text_val_logits.npz")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = train_text(
        out_dir=args.out_dir,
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
