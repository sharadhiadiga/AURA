"""Lightweight dependency-free tests for Part 5 inference, preprocessing, and calibration.

Note: PyTorch/Transformers/MediaPipe/Librosa are not installed locally, so
full neural-network forward passes and GPU training are unverified here and
must be run on Google Colab / Kaggle GPU per ml/README.md.
"""

from __future__ import annotations

import io
import json
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

from app.core.config import EXPECTED_LABELS
from app.inference.behavior import BehaviorStubModel
from app.inference.calibration import apply_temperature_scaling, load_calibration
from app.inference.face import FaceModel, ModelUnavailableError
from app.inference.models_nn import (
    MissingMLDependencyError,
    build_face_resnet50,
    build_speech_cnn_bilstm,
)
from app.inference.preprocessing import (
    AFFECTNET_TO_8,
    SPEECH_N_MFCC,
    SPEECH_TARGET_FRAMES,
    compute_ece,
    compute_rms,
    goemotions_soft_target,
    normalize_rgb_image,
    pad_or_trim_audio,
    pad_or_trim_mfcc,
    speaker_wise_split,
    validate_probs_and_confidence,
)
from app.inference.speech import SpeechModel
from app.inference.text import TextModel

ML_CAL_DIR = Path(__file__).resolve().parents[2] / "ml" / "training" / "calibration"
if str(ML_CAL_DIR) not in sys.path:
    sys.path.insert(0, str(ML_CAL_DIR))

from fit_temperature import fit_all_modalities, fit_temperature_from_logits  # noqa: E402


def _make_wav_bytes(samples: np.ndarray, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def test_normal_mode_unavailable_models_do_not_fake_predictions(tmp_path: Path) -> None:
    face = FaceModel(weights_path=tmp_path / "missing_face.pt", allow_stub=False)
    speech = SpeechModel(weights_path=tmp_path / "missing_speech.pt", allow_stub=False)
    text = TextModel(weights_dir=tmp_path / "missing_text_dir", allow_stub=False)
    behavior = BehaviorStubModel()

    assert not face.is_available
    assert not speech.is_available
    assert not text.is_available

    with pytest.raises(ModelUnavailableError):
        face.load()
    with pytest.raises(ModelUnavailableError):
        speech.load()
    with pytest.raises(ModelUnavailableError):
        text.load()

    tone = _make_wav_bytes(0.2 * np.sin(np.linspace(0, 100, 16000, dtype=np.float32)))
    assert face.predict([b"frame-bytes"]) is None
    assert speech.predict(tone) is None
    assert text.predict("I feel calm today") is None
    assert behavior.predict({"iki_mean": 0.2}) is None


def test_explicit_stub_mode_and_invalid_inputs(tmp_path: Path) -> None:
    face = FaceModel(weights_path=tmp_path / "missing.pt", allow_stub=True)
    speech = SpeechModel(weights_path=tmp_path / "missing.pt", allow_stub=True)
    text = TextModel(weights_dir=tmp_path / "missing", allow_stub=True)

    # Empty / silent / invalid inputs still return None even with allow_stub=True
    assert face.predict([]) is None
    assert face.predict([b""]) is None
    silent_wav = _make_wav_bytes(np.zeros(16000, dtype=np.float32))
    assert speech.predict(silent_wav) is None
    assert speech.predict(b"not-a-wav") is None
    assert text.predict("") is None
    assert text.predict("   \n\t ") is None

    # Valid non-empty inputs return flagged dev stubs
    face_res = face.predict([b"fake-jpeg"])
    tone_wav = _make_wav_bytes(0.2 * np.sin(np.linspace(0, 100, 16000, dtype=np.float32)))
    speech_res = speech.predict(tone_wav)
    text_res = text.predict("feeling good")

    for res in (face_res, speech_res, text_res):
        assert res is not None
        assert res["extra"].get("stub") is True
        validate_probs_and_confidence(res["probs"], res["confidence"])
        assert res["confidence"] == pytest.approx(max(res["probs"]), abs=1e-6)


def test_goemotions_and_affectnet_mappings() -> None:
    # Multi-label soft target normalization
    soft = goemotions_soft_target(["joy", "relief"])
    assert soft is not None
    assert soft.sum() == pytest.approx(1.0, abs=1e-6)
    assert soft[EXPECTED_LABELS.index("happy")] == pytest.approx(0.5)
    assert soft[EXPECTED_LABELS.index("calm")] == pytest.approx(0.5)

    # Neutral and unknown handling
    neutral = goemotions_soft_target(["neutral"])
    assert neutral is not None
    assert neutral[EXPECTED_LABELS.index("neutral")] == pytest.approx(1.0)
    assert goemotions_soft_target(["unknown_label"]) is None

    # AffectNet mapping includes contempt -> disgust and omits calm
    assert AFFECTNET_TO_8["contempt"] == "disgust"
    assert "calm" not in AFFECTNET_TO_8.values()


def test_preprocessing_and_speaker_wise_split() -> None:
    img = np.full((224, 224, 3), 128, dtype=np.uint8)
    chw = normalize_rgb_image(img)
    assert chw.shape == (3, 224, 224)

    assert compute_rms(np.zeros(100, dtype=np.float32)) == 0.0
    assert pad_or_trim_audio(np.ones(100, dtype=np.float32)).shape == (48000,)
    mfcc = np.ones((SPEECH_N_MFCC, 50), dtype=np.float32)
    assert pad_or_trim_mfcc(mfcc).shape == (SPEECH_N_MFCC, SPEECH_TARGET_FRAMES)

    speakers = [f"spk_{i // 4}" for i in range(40)]  # 10 speakers, 4 clips each
    tr, va, te = speaker_wise_split(speakers, val_ratio=0.2, test_ratio=0.2, seed=42)
    tr_spk = {speakers[i] for i in tr}
    va_spk = {speakers[i] for i in va}
    te_spk = {speakers[i] for i in te}
    assert tr_spk.isdisjoint(va_spk)
    assert tr_spk.isdisjoint(te_spk)
    assert va_spk.isdisjoint(te_spk)
    assert len(tr) + len(va) + len(te) == len(speakers)


def test_temperature_scaling_and_validation_calibration(tmp_path: Path) -> None:
    logits = np.array([3.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    p_cold, c_cold = apply_temperature_scaling(logits, temperature=1.0)
    p_warm, c_warm = apply_temperature_scaling(logits, temperature=2.5)
    assert sum(p_cold) == pytest.approx(1.0, abs=1e-6)
    assert sum(p_warm) == pytest.approx(1.0, abs=1e-6)
    assert c_warm < c_cold

    with pytest.raises(ValueError, match="Temperature"):
        apply_temperature_scaling(logits, temperature=0.0)

    # Fit temperature on synthetic validation logits and write calibration.json
    rng = np.random.default_rng(7)
    val_logits = rng.normal(0.0, 2.5, size=(64, 8)).astype(np.float32)
    val_labels = rng.integers(0, 8, size=(64,)).astype(np.int64)
    t, ece_before, ece_after = fit_temperature_from_logits(val_logits, val_labels)
    assert 0.1 <= t <= 10.0
    assert 0.0 <= ece_before <= 1.0
    assert 0.0 <= ece_after <= 1.0

    logits_dir = tmp_path / "logits"
    logits_dir.mkdir()
    np.savez(logits_dir / "text_val_logits.npz", logits=val_logits, labels=val_labels)
    cal_out = tmp_path / "calibration.json"
    fit_all_modalities(logits_dir, cal_out)
    loaded = load_calibration(cal_out)
    assert "text" in loaded and loaded["text"] > 0.0

    bad_cal = tmp_path / "bad_cal.json"
    bad_cal.write_text(json.dumps({"face": -1.0}), encoding="utf-8")
    with pytest.raises(ValueError, match="must be > 0"):
        load_calibration(bad_cal)

    # ECE helper sanity check
    perfect_probs = np.eye(8)[val_labels]
    assert compute_ece(perfect_probs, val_labels) == pytest.approx(0.0, abs=1e-6)


def test_nn_builders_raise_clear_error_without_torch() -> None:
    try:
        import torch  # noqa: F401
    except ImportError:
        with pytest.raises(MissingMLDependencyError):
            build_face_resnet50()
        with pytest.raises(MissingMLDependencyError):
            build_speech_cnn_bilstm()
