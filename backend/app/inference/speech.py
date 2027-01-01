"""Speech modality inference wrapper (TRD §5.2)."""

from __future__ import annotations

import io
import logging
import wave
from pathlib import Path
from typing import Any

import numpy as np

from app.inference.base import ModalityResult
from app.inference.calibration import apply_temperature_scaling, load_calibration
from app.inference.face import ModelUnavailableError
from app.inference.models_nn import MissingMLDependencyError, build_speech_cnn_bilstm
from app.inference.preprocessing import (
    SPEECH_HOP_LENGTH,
    SPEECH_N_FFT,
    SPEECH_N_MFCC,
    SPEECH_SAMPLE_RATE,
    compute_rms,
    make_stub_probs,
    pad_or_trim_audio,
    pad_or_trim_mfcc,
)

logger = logging.getLogger(__name__)

DEFAULT_SPEECH_WEIGHTS = (
    Path(__file__).resolve().parents[3] / "ml" / "artifacts" / "speech_cnn_bilstm.pt"
)
DEFAULT_SILENCE_RMS = 1e-3


def decode_wav_bytes(wav_bytes: bytes) -> tuple[np.ndarray, int] | None:
    """Decode mono/stereo PCM WAV bytes into float32 samples in [-1, 1]."""
    if not wav_bytes:
        return None
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            sr = wf.getframerate()
            n_frames = wf.getnframes()
            if n_frames <= 0 or sampwidth not in (1, 2, 4):
                return None
            raw = wf.readframes(n_frames)
    except (wave.Error, EOFError):
        return None

    if sampwidth == 1:
        arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    else:
        arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0

    if n_channels > 1:
        arr = arr.reshape(-1, n_channels).mean(axis=1)
    return arr, sr


class SpeechModel:
    """40-MFCC + CNN-BiLSTM speech emotion predictor."""

    name = "speech"

    def __init__(
        self,
        weights_path: str | Path | None = None,
        calibration_path: str | Path | None = None,
        *,
        silence_rms: float = DEFAULT_SILENCE_RMS,
        allow_stub: bool = False,
    ) -> None:
        self.weights_path = (
            Path(weights_path) if weights_path else DEFAULT_SPEECH_WEIGHTS
        )
        self.calibration_path = calibration_path
        self.silence_rms = silence_rms
        self.allow_stub = allow_stub
        self._model: Any = None
        self._temperature: float = 1.0
        self._loaded = False

    @property
    def is_available(self) -> bool:
        return self._loaded and self._model is not None

    def load(self) -> None:
        """Load CNN-BiLSTM checkpoint and calibration temperature."""
        if not self.weights_path.is_file():
            raise ModelUnavailableError(
                f"Speech weights not found at {self.weights_path}"
            )
        try:
            import torch
        except ImportError as exc:
            raise MissingMLDependencyError(
                "PyTorch is required to load SpeechModel weights"
            ) from exc

        model = build_speech_cnn_bilstm()
        state = torch.load(self.weights_path, map_location="cpu", weights_only=True)
        model.load_state_dict(state)
        model.eval()
        self._model = model
        temps = load_calibration(self.calibration_path)
        self._temperature = temps.get(self.name, 1.0)
        self._loaded = True

    def _extract_mfcc(self, samples: np.ndarray, sr: int) -> np.ndarray:
        try:
            import librosa
        except ImportError as exc:
            raise MissingMLDependencyError(
                "librosa is required for MFCC feature extraction"
            ) from exc

        if sr != SPEECH_SAMPLE_RATE:
            samples = librosa.resample(samples, orig_sr=sr, target_sr=SPEECH_SAMPLE_RATE)
        fixed = pad_or_trim_audio(samples)
        mfcc = librosa.feature.mfcc(
            y=fixed,
            sr=SPEECH_SAMPLE_RATE,
            n_mfcc=SPEECH_N_MFCC,
            n_fft=SPEECH_N_FFT,
            hop_length=SPEECH_HOP_LENGTH,
        )
        return pad_or_trim_mfcc(mfcc)

    def predict(self, payload: bytes | None) -> ModalityResult | None:
        """Predict 8-class emotion probabilities from WAV bytes."""
        if not isinstance(payload, (bytes, bytearray)) or len(payload) == 0:
            return None

        decoded = decode_wav_bytes(bytes(payload))
        if decoded is None:
            return None
        samples, sr = decoded
        if compute_rms(samples) < self.silence_rms:
            return None

        if not self.is_available:
            if self.weights_path.is_file():
                try:
                    self.load()
                except (ModelUnavailableError, MissingMLDependencyError) as exc:
                    logger.warning("SpeechModel unavailable: %s", exc)
            if not self.is_available:
                if self.allow_stub:
                    logger.warning("SpeechModel missing weights/deps; returning flagged dev stub")
                    probs = make_stub_probs()
                    return {
                        "probs": probs,
                        "confidence": max(probs),
                        "extra": {"stub": True},
                    }
                logger.warning("SpeechModel unavailable and allow_stub=False; returning None")
                return None

        try:
            import torch
        except ImportError:
            return None

        mfcc = self._extract_mfcc(samples, sr)
        tensor = torch.from_numpy(mfcc).unsqueeze(0)
        with torch.no_grad():
            logits = self._model(tensor).squeeze(0).cpu().numpy()

        probs, confidence = apply_temperature_scaling(logits, self._temperature)
        return {
            "probs": probs,
            "confidence": confidence,
            "extra": {},
        }
