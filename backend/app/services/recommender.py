"""Music recommendation engine per TRD §9."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any, TypedDict

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.neighbors import NearestNeighbors

from app.core.config import AuraConfig


class RankedTrack(TypedDict):
    """Scored track returned by the recommender."""

    track_id: str
    title: str
    score: float
    base: float
    prior: float
    bpm: float
    style_cluster: int | str
    duration_s: float
    audio_url: str
    valence: float
    arousal: float
    source: str


def _is_valid_feature_vector(features: Any, expected_dim: int | None = None) -> bool:
    if not isinstance(features, Sequence) or isinstance(features, (str, bytes)):
        return False
    if len(features) == 0:
        return False
    if expected_dim is not None and len(features) != expected_dim:
        return False
    try:
        arr = np.asarray(features, dtype=np.float64)
    except (TypeError, ValueError):
        return False
    if arr.ndim != 1 or not np.all(np.isfinite(arr)):
        return False
    return float(np.linalg.norm(arr)) > 1e-12


def _l2_normalize_vector(vec: np.ndarray) -> np.ndarray | None:
    if vec.ndim != 1 or vec.size == 0 or not np.all(np.isfinite(vec)):
        return None
    norm = float(np.linalg.norm(vec))
    if norm <= 1e-12:
        return None
    return vec / norm


def _is_finite_number(val: Any) -> bool:
    return (
        isinstance(val, (int, float))
        and not isinstance(val, bool)
        and math.isfinite(float(val))
    )


def compute_catalog_median_bpm(tracks: Sequence[Mapping[str, Any]]) -> float:
    """Return median BPM of valid catalog tracks, or 100.0 if none."""
    bpms = [float(t["bpm"]) for t in tracks if _is_finite_number(t.get("bpm"))]
    if not bpms:
        return 100.0
    return float(np.median(bpms))


def fit_va_to_features(tracks: Sequence[Mapping[str, Any]]) -> Ridge | None:
    """Fit Ridge regressor g: (V, A) -> feature vector on catalog annotations (TRD §9.3)."""
    valid_va: list[list[float]] = []
    valid_feats: list[np.ndarray] = []
    expected_dim: int | None = None

    for track in tracks:
        v = track.get("valence")
        a = track.get("arousal")
        feats = track.get("features")
        if not (_is_finite_number(v) and _is_finite_number(a)):
            continue
        if not _is_valid_feature_vector(feats, expected_dim=expected_dim):
            continue
        arr = _l2_normalize_vector(np.asarray(feats, dtype=np.float64))
        if arr is None:
            continue
        if expected_dim is None:
            expected_dim = arr.size
        valid_va.append([float(v), float(a)])
        valid_feats.append(arr)

    if len(valid_va) < 2:
        return None

    x_va = np.asarray(valid_va, dtype=np.float64)
    y_feats = np.vstack(valid_feats)
    model = Ridge(alpha=1.0)
    model.fit(x_va, y_feats)
    return model


def fit_features_to_va(tracks: Sequence[Mapping[str, Any]]) -> Ridge | None:
    """Fit diagnostic Ridge regressor h: features -> (V, A) per TRD §9.3."""
    valid_va: list[list[float]] = []
    valid_feats: list[np.ndarray] = []
    expected_dim: int | None = None

    for track in tracks:
        v = track.get("valence")
        a = track.get("arousal")
        feats = track.get("features")
        if not (_is_finite_number(v) and _is_finite_number(a)):
            continue
        if not _is_valid_feature_vector(feats, expected_dim=expected_dim):
            continue
        arr = _l2_normalize_vector(np.asarray(feats, dtype=np.float64))
        if arr is None:
            continue
        if expected_dim is None:
            expected_dim = arr.size
        valid_va.append([float(v), float(a)])
        valid_feats.append(arr)

    if len(valid_va) < 2:
        return None

    model = Ridge(alpha=1.0)
    model.fit(np.vstack(valid_feats), np.asarray(valid_va, dtype=np.float64))
    return model


def _apply_diversity_filter(
    candidates: Sequence[Mapping[str, Any]],
    recent_track_ids: Sequence[str],
    recent_exclude: int,
) -> list[Mapping[str, Any]]:
    if not candidates or recent_exclude <= 0 or not recent_track_ids:
        return list(candidates)

    excluded = set(recent_track_ids[-recent_exclude:])
    filtered = [t for t in candidates if t.get("track_id") not in excluded]
    if filtered:
        return filtered

    # Small-catalog fallback: avoid repeating the immediately previous track if possible
    last_track_id = recent_track_ids[-1]
    without_last = [t for t in candidates if t.get("track_id") != last_track_id]
    return without_last if without_last else list(candidates)


def recommend_tracks(
    tracks: Sequence[Mapping[str, Any]],
    target_va: tuple[float, float],
    preferences: Mapping[str, Any] | None,
    recent_track_ids: Sequence[str],
    config: AuraConfig,
    *,
    n: int | None = None,
) -> list[RankedTrack]:
    """Retrieve kNN cosine candidates and re-rank with user preference prior (TRD §9.4)."""
    if not tracks:
        return []

    top_n = config.recommend.top_n if n is None else max(1, n)
    candidates = _apply_diversity_filter(
        tracks,
        recent_track_ids,
        config.recommend.recent_exclude,
    )

    # Determine dominant valid feature dimension
    expected_dim: int | None = None
    feature_candidates: list[tuple[Mapping[str, Any], np.ndarray]] = []
    for track in candidates:
        if expected_dim is None and _is_valid_feature_vector(track.get("features")):
            expected_dim = len(track["features"])
        if _is_valid_feature_vector(track.get("features"), expected_dim=expected_dim):
            norm_vec = _l2_normalize_vector(
                np.asarray(track["features"], dtype=np.float64)
            )
            if norm_vec is not None:
                feature_candidates.append((track, norm_vec))

    prefs = preferences or {}
    affinity: Mapping[str, Any] = prefs.get("affinity", {})
    track_penalty: Mapping[str, Any] = prefs.get("track_penalty", {})
    median_bpm = compute_catalog_median_bpm(tracks)
    raw_bpm_pref = prefs.get("bpm_pref")
    bpm_pref = float(raw_bpm_pref) if _is_finite_number(raw_bpm_pref) else median_bpm
    bpm_tol = float(config.preference.bpm_tol)

    target_v, target_a = target_va
    regressor_g = fit_va_to_features(tracks)
    query_vec: np.ndarray | None = None
    if regressor_g is not None and feature_candidates:
        pred = regressor_g.predict(np.array([[target_v, target_a]], dtype=np.float64))[0]
        if pred.size == expected_dim:
            query_vec = _l2_normalize_vector(pred)

    scored: list[RankedTrack] = []
    if query_vec is not None and feature_candidates:
        feat_matrix = np.vstack([vec for _, vec in feature_candidates])
        k = min(config.recommend.knn_k, len(feature_candidates))
        nn = NearestNeighbors(n_neighbors=k, metric="cosine")
        nn.fit(feat_matrix)
        distances, indices = nn.kneighbors(query_vec.reshape(1, -1))
        for dist, idx in zip(distances[0], indices[0], strict=True):
            track, _ = feature_candidates[int(idx)]
            sim = float(np.clip(1.0 - float(dist), -1.0, 1.0))
            base = float(np.clip((sim + 1.0) / 2.0, 0.0, 1.0))
            scored.append(
                _score_track(
                    track,
                    base,
                    affinity,
                    track_penalty,
                    bpm_pref,
                    bpm_tol,
                    config.preference.affinity_init,
                )
            )
    else:
        # V-A Euclidean distance fallback when features or regressor are unavailable
        for track in candidates:
            tv = track.get("valence")
            ta = track.get("arousal")
            if not (_is_finite_number(tv) and _is_finite_number(ta)):
                continue
            dist = math.hypot(float(tv) - target_v, float(ta) - target_a)
            # Max distance in [-1, 1]^2 is 2*sqrt(2) ~= 2.8284
            base = float(np.clip(1.0 - dist / (2.0 * math.sqrt(2.0)), 0.0, 1.0))
            scored.append(
                _score_track(
                    track,
                    base,
                    affinity,
                    track_penalty,
                    bpm_pref,
                    bpm_tol,
                    config.preference.affinity_init,
                )
            )

    # Deterministic ranking with explicit tie-breakers
    scored.sort(key=lambda item: (-item["score"], -item["base"], item["track_id"]))
    return scored[:top_n]


def _score_track(
    track: Mapping[str, Any],
    base: float,
    affinity: Mapping[str, Any],
    track_penalty: Mapping[str, Any],
    bpm_pref: float,
    bpm_tol: float,
    affinity_init: float,
) -> RankedTrack:
    track_id = str(track.get("track_id", ""))
    cluster = track.get("style_cluster", 0)
    raw_aff = affinity.get(str(cluster), affinity_init)
    aff = float(np.clip(float(raw_aff) if _is_finite_number(raw_aff) else affinity_init, 0.0, 1.0))

    raw_bpm = track.get("bpm")
    bpm = float(raw_bpm) if _is_finite_number(raw_bpm) else bpm_pref
    bpm_factor = math.exp(-0.5 * ((bpm - bpm_pref) / bpm_tol) ** 2)
    prior = float(np.clip(aff * bpm_factor, 0.0, 1.0))

    raw_pen = track_penalty.get(track_id, 0.0)
    penalty = float(np.clip(float(raw_pen) if _is_finite_number(raw_pen) else 0.0, 0.0, 1.0))

    score = float(np.clip(base * prior * (1.0 - penalty), 0.0, 1.0))
    return {
        "track_id": track_id,
        "title": str(track.get("title", track_id)),
        "score": round(score, 6),
        "base": round(base, 6),
        "prior": round(prior, 6),
        "bpm": bpm,
        "style_cluster": cluster if isinstance(cluster, (int, str)) else str(cluster),
        "duration_s": float(track.get("duration_s", 45.0)),
        "audio_url": f"/v1/tracks/{track_id}/audio",
        "valence": float(track.get("valence", 0.0)),
        "arousal": float(track.get("arousal", 0.0)),
        "source": str(track.get("source", "UNKNOWN")),
    }
