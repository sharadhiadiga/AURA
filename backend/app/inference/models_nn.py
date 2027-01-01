"""Shared PyTorch model architectures used by both training and inference (TRD §5).

All PyTorch imports are lazy so lightweight backend/API tests run without torch.
"""

from __future__ import annotations

from typing import Any

from app.core.config import EXPECTED_LABELS
from app.inference.preprocessing import SPEECH_N_MFCC


class MissingMLDependencyError(RuntimeError):
    """Raised when an optional ML runtime dependency is not installed."""


def _require_torch() -> tuple[Any, Any]:
    try:
        import torch
        import torch.nn as nn
    except ImportError as exc:
        raise MissingMLDependencyError(
            "PyTorch is not installed in this environment. "
            "Train and run full models on Colab/Kaggle or install ml/requirements-ml.txt."
        ) from exc
    return torch, nn


def build_face_resnet50(
    num_classes: int = len(EXPECTED_LABELS),
    pretrained: bool = False,
) -> Any:
    """Build ResNet-50 with 8-class emotion head + 2-unit tanh V-A head (TRD §5.1)."""
    _, nn = _require_torch()
    try:
        from torchvision import models
    except ImportError as exc:
        raise MissingMLDependencyError(
            "torchvision is required for FaceResNet50"
        ) from exc

    weights = models.ResNet50_Weights.IMAGENET1K_V2 if pretrained else None
    backbone = models.resnet50(weights=weights)
    in_features = backbone.fc.in_features
    backbone.fc = nn.Identity()

    class FaceResNet50(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.backbone = backbone
            self.emotion_head = nn.Linear(in_features, num_classes)
            self.va_head = nn.Sequential(nn.Linear(in_features, 2), nn.Tanh())

        def forward(self, x: Any) -> tuple[Any, Any]:
            feats = self.backbone(x)
            return self.emotion_head(feats), self.va_head(feats)

    return FaceResNet50()


def build_speech_cnn_bilstm(
    n_mfcc: int = SPEECH_N_MFCC,
    num_classes: int = len(EXPECTED_LABELS),
    lstm_hidden: int = 128,
) -> Any:
    """Build 3-block Conv1D + BiLSTM speech emotion classifier (TRD §5.2)."""
    _, nn = _require_torch()

    class SpeechCNNBiLSTM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.conv = nn.Sequential(
                nn.Conv1d(n_mfcc, 64, kernel_size=3, padding=1),
                nn.BatchNorm1d(64),
                nn.ReLU(),
                nn.MaxPool1d(2),
                nn.Conv1d(64, 128, kernel_size=3, padding=1),
                nn.BatchNorm1d(128),
                nn.ReLU(),
                nn.MaxPool1d(2),
                nn.Conv1d(128, 128, kernel_size=3, padding=1),
                nn.BatchNorm1d(128),
                nn.ReLU(),
                nn.MaxPool1d(2),
            )
            self.lstm = nn.LSTM(
                input_size=128,
                hidden_size=lstm_hidden,
                batch_first=True,
                bidirectional=True,
            )
            self.classifier = nn.Sequential(
                nn.Dropout(0.3),
                nn.Linear(lstm_hidden * 2, num_classes),
            )

        def forward(self, x: Any) -> Any:
            # x: (B, n_mfcc, T)
            h = self.conv(x)  # (B, 128, T')
            h = h.transpose(1, 2)  # (B, T', 128)
            out, _ = self.lstm(h)  # (B, T', 256)
            pooled = out.mean(dim=1)
            return self.classifier(pooled)

    return SpeechCNNBiLSTM()
