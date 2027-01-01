"""Unit tests for simulated track generation and recommender service (TRD §9, §17.1)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

from app.core.config import get_config
from app.services.recommender import recommend_tracks

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from seed_tracks import (  # noqa: E402
    FEATURE_DIM,
    generate_simulated_tracks,
    standardize_and_normalize_features,
)


def test_simulated_catalog_reproducible_and_flagged() -> None:
    t1 = generate_simulated_tracks(n=200, seed=42)
    t2 = generate_simulated_tracks(n=200, seed=42)
    assert len(t1) == 200
    assert t1 == t2

    for track in t1:
        assert track["source"] == "SIMULATED"
        assert track["path"] is None
        assert len(track["features"]) == FEATURE_DIM
        assert -1.0 <= track["valence"] <= 1.0
        assert -1.0 <= track["arousal"] <= 1.0
        norm = math.sqrt(sum(x * x for x in track["features"]))
        assert norm == pytest.approx(1.0, abs=1e-4)


def test_zero_variance_and_zero_norm_features_handled() -> None:
    # Constant column (zero variance) and all-zero row
    mat = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.0, 1.0, 2.0],
            [0.0, 2.0, 4.0],
        ],
        dtype=np.float64,
    )
    out = standardize_and_normalize_features(mat)
    assert np.all(np.isfinite(out))
    norms = np.linalg.norm(out, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-6)


def test_recommender_scores_in_bounds_and_cold_start() -> None:
    cfg = get_config()
    catalog = generate_simulated_tracks(n=200, seed=42)
    recs = recommend_tracks(
        tracks=catalog,
        target_va=(0.5, 0.0),
        preferences=None,
        recent_track_ids=[],
        config=cfg,
    )
    assert len(recs) == cfg.recommend.top_n
    for item in recs:
        assert 0.0 <= item["score"] <= 1.0
        assert 0.0 <= item["base"] <= 1.0
        assert 0.0 <= item["prior"] <= 1.0
        assert item["source"] == "SIMULATED"


def test_ranking_changes_after_affinity_and_bpm_changes() -> None:
    cfg = get_config()
    catalog = generate_simulated_tracks(n=200, seed=42)

    # Pick a target cluster from the catalog that wasn't #1 under uniform affinity
    baseline = recommend_tracks(catalog, (0.2, 0.2), None, [], cfg, n=10)
    top_cluster = str(baseline[0]["style_cluster"])
    other_cluster = str(next(c for c in range(8) if str(c) != top_cluster))

    boosted_prefs = {
        "affinity": {
            str(c): (1.0 if str(c) == other_cluster else 0.05) for c in range(8)
        },
        "bpm_pref": 110.0,
        "track_penalty": {},
    }
    reranked = recommend_tracks(catalog, (0.2, 0.2), boosted_prefs, [], cfg, n=5)
    assert str(reranked[0]["style_cluster"]) == other_cluster
    assert [r["track_id"] for r in reranked] != [r["track_id"] for r in baseline[:5]]


def test_track_penalty_demotes_track() -> None:
    cfg = get_config()
    catalog = generate_simulated_tracks(n=200, seed=42)
    first_pick = recommend_tracks(catalog, (0.3, 0.1), None, [], cfg, n=5)
    target_id = first_pick[0]["track_id"]

    penalized = recommend_tracks(
        catalog,
        (0.3, 0.1),
        {"track_penalty": {target_id: 0.8}},
        [],
        cfg,
        n=5,
    )
    assert penalized[0]["track_id"] != target_id


def test_recently_played_tracks_excluded_and_small_catalog_fallback() -> None:
    cfg = get_config()
    catalog = generate_simulated_tracks(n=200, seed=42)
    first_five = recommend_tracks(catalog, (0.0, 0.0), None, [], cfg, n=5)
    recent_ids = [t["track_id"] for t in first_five]

    next_five = recommend_tracks(catalog, (0.0, 0.0), None, recent_ids, cfg, n=5)
    next_ids = {t["track_id"] for t in next_five}
    assert next_ids.isdisjoint(set(recent_ids))

    # Small catalog (2 tracks) with both in recent: should still return a track != last
    tiny = catalog[:2]
    tiny_recs = recommend_tracks(
        tiny,
        (0.0, 0.0),
        None,
        [tiny[0]["track_id"], tiny[1]["track_id"]],
        cfg,
        n=5,
    )
    assert len(tiny_recs) == 1
    assert tiny_recs[0]["track_id"] == tiny[0]["track_id"]


def test_empty_malformed_and_deterministic_tie_breaking() -> None:
    cfg = get_config()
    assert recommend_tracks([], (0.0, 0.0), None, [], cfg) == []

    # Malformed tracks (NaN, empty features, wrong dim, zero-norm) alongside valid ones
    malformed_catalog = [
        {"track_id": "bad_nan", "features": [float("nan")] * 21, "bpm": 100, "valence": 0.0, "arousal": 0.0},
        {"track_id": "bad_empty", "features": [], "bpm": 100, "valence": 0.0, "arousal": 0.0},
        {"track_id": "bad_zero", "features": [0.0] * 21, "bpm": 100, "valence": 0.0, "arousal": 0.0},
        {"track_id": "trk_b", "title": "B", "features": [1.0] + [0.0] * 20, "bpm": 100.0, "style_cluster": 0, "valence": 0.5, "arousal": 0.0, "source": "SIMULATED"},
        {"track_id": "trk_a", "title": "A", "features": [1.0] + [0.0] * 20, "bpm": 100.0, "style_cluster": 0, "valence": 0.5, "arousal": 0.0, "source": "SIMULATED"},
    ]
    recs = recommend_tracks(malformed_catalog, (0.5, 0.0), None, [], cfg, n=5)
    assert [r["track_id"] for r in recs] == ["trk_a", "trk_b"]
