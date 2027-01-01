"""Face modality inference wrapper (TRD §5.1)."""

from __future__ import annotations

import io
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from app.inference.base import ModalityResult
from app.inference.calibration import apply_temperature_scaling, load_calibration
from app.inference.models_nn import MissingMLDependencyError, build_face_resnet50
from app.inference.preprocessing import make_stub_probs, normalize_rgb_image

logger = logging.getLogger(__name__)

DEFAULT_FACE_WEIGHTS = (
    Path(__file__).resolve().parents[3] / "ml" / "artifacts" / "face_resnet50.pt"
)


class ModelUnavailableError(RuntimeError):
    """Raised when a required model artifact or ML runtime is unavailable."""


class FaceModel:
    """MediaPipe face crop + ResNet-50 emotion & V-A predictor."""

    name = "face"

    def __init__(
        self,
        weights_path: str | Path | None = None,
        calibration_path: str | Path | None = None,
        *,
        allow_stub: bool = False,
    ) -> None:
        self.weights_path = Path(weights_path) if weights_path else DEFAULT_FACE_WEIGHTS
        self.calibration_path = calibration_path
        self.allow_stub = allow_stub
        self._model: Any = None
        self._temperature: float = 1.0
        self._loaded = False

    @property
    def is_available(self) -> bool:
        return self._loaded and self._model is not None

    def load(self) -> None:
        """Load ResNet-50 checkpoint and calibration temperature."""
        if not self.weights_path.is_file():
            raise ModelUnavailableError(
                f"Face weights not found at {self.weights_path}"
            )
        try:
            import torch
        except ImportError as exc:
            raise MissingMLDependencyError(
                "PyTorch is required to load FaceModel weights"
            ) from exc

        model = build_face_resnet50(pretrained=False)
        state = torch.load(self.weights_path, map_location="cpu", weights_only=True)
        model.load_state_dict(state)
        model.eval()
        self._model = model
        temps = load_calibration(self.calibration_path)
        self._temperature = temps.get(self.name, 1.0)
        self._loaded = True

    def _detect_and_crop(self, frame_bytes: bytes) -> np.ndarray | None:
        try:
            import cv2
            import mediapipe as mp
        except ImportError as exc:
            raise MissingMLDependencyError(
                "opencv-python and mediapipe are required for face detection"
            ) from exc

        arr = np.frombuffer(frame_bytes, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None or bgr.size == 0:
            return None
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w, _ = rgb.shape

        with mp.solutions.face_detection.FaceDetection(
            model_selection=0,
            min_detection_confidence=0.5,
        ) as detector:
            res = detector.process(rgb)
            if not res.detections:
                return None
            box = res.detections[0].location_data.relative_bounding_box
            margin = 0.15
            x1 = max(0, int((box.xmin - margin * box.width) * w))
            y1 = max(0, int((box.ymin - margin * box.height) * h))
            x2 = min(w, int((box.xmin + (1 + margin) * box.width) * w))
            y2 = min(h, int((box.ymin + (1 + margin) * box.height) * h))
            if x2 <= x1 or y2 <= y1:
                return None
            crop = cv2.resize(rgb[y1:y2, x1:x2], (224, 224))
            return normalize_rgb_image(crop)

    def predict(self, payload: Sequence[bytes] | None) -> ModalityResult | None:
        """Predict 8-class probabilities and V-A from 1-6 JPEG frames."""
        if not payload:
            return None
        valid_frames = [f for f in payload if isinstance(f, (bytes, bytearray)) and len(f) > 0]
        if not valid_frames:
            return None

        if not self.is_available:
            if self.weights_path.is_file():
                try:
                    self.load()
                except (ModelUnavailableError, MissingMLDependencyError) as exc:
                    logger.warning("FaceModel unavailable: %s", exc)
            if not self.is_available:
                if self.allow_stub:
                    logger.warning("FaceModel missing weights/deps; returning flagged dev stub")
                    probs = make_stub_probs()
                    return {
                        "probs": probs,
                        "confidence": max(probs),
                        "extra": {"va": [0.0, 0.0], "stub": True},
                    }
                logger.warning("FaceModel unavailable and allow_stub=False; returning None")
                return None

        try:
            import torch
        except ImportError:
            return None

        tensors: list[np.ndarray] = []
        for frame_bytes in valid_frames:
            cropped = self._detect_and_crop(bytes(frame_bytes))
            if cropped is not None:
                tensors.append(cropped)
        if not tensors:
            return None

        batch = torch.from_numpy(np.stack(tensors, axis=0))
        with torch.no_grad():
            logits, va = self._model(batch)
            mean_logits = logits.mean(dim=0).cpu().numpy()
            mean_va = va.mean(dim=0).cpu().numpy()

        probs, confidence = apply_temperature_scaling(mean_logits, self._temperature)
        return {
            "probs": probs,
            "confidence": confidence,
            "extra": {"va": [float(mean_va[0]), float(mean_va[1])]},
        }


def _unused_io_ref() -> type[io.BytesIO]:
    return io.BytesIO
