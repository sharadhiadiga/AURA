"""Dynamic confidence-weighted multimodal fusion (TRD §7, §8.3)."""

from __future__ import annotations

from collections.abc import Mapping

from app.inference.base import ModalityResult


class NoModalitiesError(ValueError):
    """Raised when no active (non-None) modalities are available for fusion."""

    def __init__(self, message: str = "no_modalities") -> None:
        super().__init__(message)


def fuse(
    results: Mapping[str, ModalityResult | None],
    num_classes: int = 8,
) -> tuple[list[float], dict[str, float]]:
    """Fuse active modality probability vectors using normalized confidences.

    Returns:
        A tuple ``(e_fused, weights)`` where ``e_fused`` has length ``num_classes``
        and ``weights`` maps every key in ``results`` to its normalized weight
        (``0.0`` for ``None`` modalities). If all active modalities have zero
        confidence, weights fall back to uniform over the active set.
    """
    active = {name: res for name, res in results.items() if res is not None}
    if not active:
        raise NoModalitiesError("no_modalities")

    for name, res in active.items():
        if len(res["probs"]) != num_classes:
            raise ValueError(
                f"Modality '{name}' probs length must be {num_classes} "
                f"(got {len(res['probs'])})"
            )
        if res["confidence"] < 0.0:
            raise ValueError(
                f"Modality '{name}' confidence must be non-negative "
                f"(got {res['confidence']})"
            )

    total_conf = sum(res["confidence"] for res in active.values())
    weights: dict[str, float] = {}

    if total_conf <= 0.0:
        uniform = 1.0 / len(active)
        for name in results:
            weights[name] = uniform if name in active else 0.0
    else:
        for name in results:
            weights[name] = (
                active[name]["confidence"] / total_conf if name in active else 0.0
            )

    e_fused = [
        sum(weights[name] * active[name]["probs"][idx] for name in active)
        for idx in range(num_classes)
    ]
    return e_fused, weights


def compute_state_confidence(
    results: Mapping[str, ModalityResult | None],
    weights: Mapping[str, float],
) -> float:
    """Compute weighted mean of active modality confidences (TRD §8.3)."""
    return sum(
        weights.get(name, 0.0) * res["confidence"]
        for name, res in results.items()
        if res is not None
    )
