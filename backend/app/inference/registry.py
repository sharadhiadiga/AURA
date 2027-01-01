"""Thread-safe model registry and bounded concurrent inference runner (TRD §5, §18)."""

from __future__ import annotations

import asyncio
import logging
import math
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from app.core.config import AuraConfig
from app.core.security import EnvSettings
from app.inference.base import ModalityModel, ModalityResult
from app.inference.behavior import BehaviorStubModel
from app.inference.calibration import DEFAULT_CALIBRATION_PATH, load_calibration
from app.inference.face import FaceModel, ModelUnavailableError
from app.inference.models_nn import MissingMLDependencyError
from app.inference.speech import SpeechModel
from app.inference.text import TextModel

logger = logging.getLogger(__name__)

InferenceStatus = str  # "ok" | "stub" | "unusable" | "unavailable" | "error"


def validate_modality_result(
    result: Any,
    num_classes: int,
) -> ModalityResult | None:
    """Validate ModalityResult probs, confidence, and optional V-A before fusion."""
    if not isinstance(result, Mapping):
        return None

    probs = result.get("probs")
    confidence = result.get("confidence")
    extra = result.get("extra", {})

    if not isinstance(probs, Sequence) or isinstance(probs, (str, bytes)):
        return None
    if len(probs) != num_classes:
        return None

    clean_probs: list[float] = []
    for p in probs:
        if isinstance(p, bool) or not isinstance(p, (int, float)):
            return None
        val = float(p)
        if not math.isfinite(val) or val < 0.0:
            return None
        clean_probs.append(val)

    if abs(sum(clean_probs) - 1.0) > 1e-4:
        return None

    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        return None
    conf_val = float(confidence)
    if not math.isfinite(conf_val) or not (0.0 <= conf_val <= 1.0):
        return None

    clean_extra: dict[str, Any] = dict(extra) if isinstance(extra, Mapping) else {}
    if "va" in clean_extra and clean_extra["va"] is not None:
        va_raw = clean_extra["va"]
        if (
            not isinstance(va_raw, Sequence)
            or isinstance(va_raw, (str, bytes))
            or len(va_raw) != 2
        ):
            clean_extra.pop("va", None)
        else:
            v_raw, a_raw = va_raw[0], va_raw[1]
            if (
                isinstance(v_raw, bool)
                or isinstance(a_raw, bool)
                or not isinstance(v_raw, (int, float))
                or not isinstance(a_raw, (int, float))
            ):
                clean_extra.pop("va", None)
            else:
                vf, af = float(v_raw), float(a_raw)
                if not (math.isfinite(vf) and math.isfinite(af)):
                    clean_extra.pop("va", None)
                else:
                    clean_extra["va"] = [
                        max(-1.0, min(1.0, vf)),
                        max(-1.0, min(1.0, af)),
                    ]

    return {
        "probs": clean_probs,
        "confidence": conf_val,
        "extra": clean_extra,
    }


class ModelRegistry:
    """Manages shared modality models with thread-safe bounded concurrency."""

    def __init__(
        self,
        *,
        face: ModalityModel | None = None,
        speech: ModalityModel | None = None,
        text: ModalityModel | None = None,
        behavior: ModalityModel | None = None,
        calibration_path: str | Path | None = None,
        allow_stub: bool = False,
        max_concurrent_inference: int = 2,
    ) -> None:
        self.allow_stub = allow_stub
        self.calibration_path = (
            Path(calibration_path) if calibration_path else DEFAULT_CALIBRATION_PATH
        )
        self.face: ModalityModel = face or FaceModel(
            calibration_path=self.calibration_path,
            allow_stub=allow_stub,
        )
        self.speech: ModalityModel = speech or SpeechModel(
            calibration_path=self.calibration_path,
            allow_stub=allow_stub,
        )
        self.text: ModalityModel = text or TextModel(
            calibration_path=self.calibration_path,
            allow_stub=allow_stub,
        )
        self.behavior: ModalityModel = behavior or BehaviorStubModel()
        self.max_concurrent_inference = max(1, int(max_concurrent_inference))
        self._locks: dict[str, threading.Lock] = {
            "face": threading.Lock(),
            "speech": threading.Lock(),
            "text": threading.Lock(),
            "behavior": threading.Lock(),
        }
        self._semaphore: asyncio.Semaphore | None = None
        self._semaphore_loop: asyncio.AbstractEventLoop | None = None

    @classmethod
    def from_settings(
        cls,
        settings: EnvSettings,
        config: AuraConfig,
        *,
        allow_stub_override: bool | None = None,
    ) -> ModelRegistry:
        """Build a ModelRegistry from environment settings and AuraConfig."""
        allow_stub = (
            settings.aura_allow_stub_inference
            if allow_stub_override is None
            else allow_stub_override
        )
        cal_path = settings.aura_calibration_path or DEFAULT_CALIBRATION_PATH
        return cls(
            face=FaceModel(
                weights_path=settings.aura_face_weights,
                calibration_path=cal_path,
                allow_stub=allow_stub,
            ),
            speech=SpeechModel(
                weights_path=settings.aura_speech_weights,
                calibration_path=cal_path,
                allow_stub=allow_stub,
            ),
            text=TextModel(
                weights_dir=settings.aura_text_weights_dir,
                calibration_path=cal_path,
                allow_stub=allow_stub,
            ),
            behavior=BehaviorStubModel(),
            calibration_path=cal_path,
            allow_stub=allow_stub,
            max_concurrent_inference=config.limits.max_concurrent_inference,
        )

    def _get_semaphore(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        if self._semaphore is None or self._semaphore_loop is not loop:
            self._semaphore = asyncio.Semaphore(self.max_concurrent_inference)
            self._semaphore_loop = loop
        return self._semaphore

    def load_all(self) -> None:
        """Validate calibration and load modality models per TRD §18 startup rules."""
        errors: list[str] = []

        if not self.calibration_path.is_file():
            msg = f"Missing calibration artifact: {self.calibration_path}"
            if self.allow_stub:
                logger.warning("%s (explicit stub mode enabled)", msg)
            else:
                errors.append(msg)
        else:
            try:
                load_calibration(self.calibration_path)
            except Exception as exc:
                msg = f"Invalid calibration artifact ({self.calibration_path}): {exc}"
                if self.allow_stub:
                    logger.warning("%s (explicit stub mode enabled)", msg)
                else:
                    errors.append(msg)

        for name, model in (
            ("face", self.face),
            ("speech", self.speech),
            ("text", self.text),
        ):
            load_fn = getattr(model, "load", None)
            if callable(load_fn):
                try:
                    load_fn()
                except (ModelUnavailableError, MissingMLDependencyError) as exc:
                    msg = f"{name}: {exc}"
                    if self.allow_stub:
                        logger.warning(
                            "Explicit stub mode enabled; %s will emit flagged stubs",
                            msg,
                        )
                    else:
                        errors.append(msg)

        if errors:
            raise ModelUnavailableError(
                "Startup aborted because required ML artifacts are missing or unloadable: "
                + "; ".join(errors)
            )

        if self.allow_stub:
            logger.warning(
                "AURA running with explicit stub inference enabled "
                "(simulated predictions will be flagged stub=true)"
            )

    def _predict_sync(
        self,
        modality: str,
        payload: Any,
        num_classes: int,
    ) -> tuple[ModalityResult | None, InferenceStatus]:
        model = getattr(self, modality, None)
        if model is None:
            return None, "unavailable"

        lock = self._locks[modality]
        with lock:
            is_avail = getattr(model, "is_available", True)
            model_allow_stub = getattr(model, "allow_stub", self.allow_stub)
            try:
                raw = model.predict(payload)
            except (ModelUnavailableError, MissingMLDependencyError) as exc:
                logger.warning("Modality '%s' unavailable during predict: %s", modality, exc)
                return None, "unavailable"
            except Exception as exc:
                logger.exception(
                    "Modality '%s' inference failed (%s)",
                    modality,
                    type(exc).__name__,
                )
                return None, "error"

        if raw is None:
            if not is_avail and not model_allow_stub:
                return None, "unavailable"
            return None, "unusable"

        validated = validate_modality_result(raw, num_classes)
        if validated is None:
            logger.warning("Modality '%s' returned malformed ModalityResult", modality)
            return None, "error"

        if validated["extra"].get("stub") is True:
            return validated, "stub"
        return validated, "ok"

    async def run_concurrent(
        self,
        payloads: Mapping[str, Any],
        active_modalities: Sequence[str],
        *,
        num_classes: int = 8,
    ) -> dict[str, tuple[ModalityResult | None, InferenceStatus]]:
        """Run modality predictions concurrently with bounded semaphore and locks."""
        sem = self._get_semaphore()

        async def _run_one(mod: str) -> tuple[str, tuple[ModalityResult | None, InferenceStatus]]:
            async with sem:
                res = await asyncio.to_thread(
                    self._predict_sync,
                    mod,
                    payloads.get(mod),
                    num_classes,
                )
                return mod, res

        pairs = await asyncio.gather(*(_run_one(mod) for mod in active_modalities))
        return dict(pairs)
