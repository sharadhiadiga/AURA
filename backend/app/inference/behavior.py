"""Behavioral keystroke modality stub (MVP stub per TRD §5.4)."""

from __future__ import annotations

from typing import Any

from app.inference.base import ModalityResult


class BehaviorStubModel:
    """MVP stub for behavioral keystroke model; always returns None."""

    name = "behavior"

    def predict(self, payload: Any) -> ModalityResult | None:
        del payload
        return None
