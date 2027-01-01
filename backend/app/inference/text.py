"""Text modality inference wrapper (TRD §5.3)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.inference.base import ModalityResult
from app.inference.calibration import apply_temperature_scaling, load_calibration
from app.inference.face import ModelUnavailableError
from app.inference.models_nn import MissingMLDependencyError
from app.inference.preprocessing import TEXT_MAX_LENGTH, make_stub_probs

logger = logging.getLogger(__name__)

DEFAULT_TEXT_WEIGHTS = (
    Path(__file__).resolve().parents[3] / "ml" / "artifacts" / "text_distilbert"
)


class TextModel:
    """Fine-tuned DistilBERT 8-class text emotion predictor."""

    name = "text"

    def __init__(
        self,
        weights_dir: str | Path | None = None,
        calibration_path: str | Path | None = None,
        *,
        allow_stub: bool = False,
    ) -> None:
        self.weights_dir = Path(weights_dir) if weights_dir else DEFAULT_TEXT_WEIGHTS
        self.calibration_path = calibration_path
        self.allow_stub = allow_stub
        self._model: Any = None
        self._tokenizer: Any = None
        self._temperature: float = 1.0
        self._loaded = False

    @property
    def is_available(self) -> bool:
        return self._loaded and self._model is not None and self._tokenizer is not None

    def load(self) -> None:
        """Load fine-tuned DistilBERT model/tokenizer and calibration temperature."""
        if not self.weights_dir.is_dir():
            raise ModelUnavailableError(
                f"Text model directory not found at {self.weights_dir}"
            )
        try:
            from transformers import (
                AutoModelForSequenceClassification,
                AutoTokenizer,
            )
        except ImportError as exc:
            raise MissingMLDependencyError(
                "transformers and torch are required to load TextModel"
            ) from exc

        self._tokenizer = AutoTokenizer.from_pretrained(str(self.weights_dir))
        self._model = AutoModelForSequenceClassification.from_pretrained(
            str(self.weights_dir)
        )
        self._model.eval()
        temps = load_calibration(self.calibration_path)
        self._temperature = temps.get(self.name, 1.0)
        self._loaded = True

    def predict(self, payload: str | None) -> ModalityResult | None:
        """Predict 8-class probabilities from text (None if empty/whitespace)."""
        if not isinstance(payload, str) or not payload.strip():
            return None

        if not self.is_available:
            if self.weights_dir.is_dir():
                try:
                    self.load()
                except (ModelUnavailableError, MissingMLDependencyError) as exc:
                    logger.warning("TextModel unavailable: %s", exc)
            if not self.is_available:
                if self.allow_stub:
                    logger.warning("TextModel missing weights/deps; returning flagged dev stub")
                    probs = make_stub_probs()
                    return {
                        "probs": probs,
                        "confidence": max(probs),
                        "extra": {"stub": True},
                    }
                logger.warning("TextModel unavailable and allow_stub=False; returning None")
                return None

        try:
            import torch
        except ImportError:
            return None

        encoded = self._tokenizer(
            payload.strip(),
            truncation=True,
            max_length=TEXT_MAX_LENGTH,
            return_tensors="pt",
        )
        with torch.no_grad():
            logits = self._model(**encoded).logits.squeeze(0).cpu().numpy()

        probs, confidence = apply_temperature_scaling(logits, self._temperature)
        return {
            "probs": probs,
            "confidence": confidence,
            "extra": {},
        }
