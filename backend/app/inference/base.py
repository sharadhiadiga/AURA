"""Common modality inference interfaces per TRD §5."""

from __future__ import annotations

from typing import Any, Protocol, TypedDict


class ModalityResult(TypedDict):
    """Standard output from a single modality classifier."""

    probs: list[float]
    confidence: float
    extra: dict[str, Any]


class ModalityModel(Protocol):
    """Common interface implemented by all modality models."""

    name: str

    def predict(self, payload: Any) -> ModalityResult | None:
        """Return a ModalityResult, or None if the input is missing or unusable."""
        ...
