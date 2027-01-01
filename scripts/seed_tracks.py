"""Seed the AURA music catalog into MongoDB (DEAM audio or --simulate).

Usage:
  python scripts/seed_tracks.py --simulate --n 200 --seed 42
  python scripts/seed_tracks.py --audio-dir ml/data/music/audio --annotations ml/data/music/annotations.csv
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import os
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.cluster import KMeans

FEATURE_DIM = 21  # 1 tempo + 2 rms + 3 spectral + 1 onset + 13 mfcc + 1 zcr


def standardize_and_normalize_features(matrix: np.ndarray) -> np.ndarray:
    """Standardize columns (catalog mean/std) then L2-normalize each row safely."""
    if matrix.size == 0:
        return matrix
    arr = np.asarray(matrix, dtype=np.float64)
    mean = np.mean(arr, axis=0)
    std = np.std(arr, axis=0)
    std = np.where(std < 1e-12, 1.0, std)
    standardized = (arr - mean) / std

    norms = np.linalg.norm(standardized, axis=1, keepdims=True)
    safe_norms = np.where(norms < 1e-12, 1.0, norms)
    normalized = standardized / safe_norms

    # Replace any zero-norm rows with a unit vector on axis 0
    zero_mask = (norms[:, 0] < 1e-12)
    if np.any(zero_mask):
        normalized[zero_mask] = 0.0
        normalized[zero_mask, 0] = 1.0
    return normalized


def generate_simulated_tracks(n: int = 200, seed: int = 42) -> list[dict[str, Any]]:
    """Generate n clearly labelled SIMULATED tracks without touching MongoDB."""
    if n <= 0:
        return []

    rng = np.random.default_rng(seed)
    valences = rng.uniform(-1.0, 1.0, size=n)
    arousals = rng.uniform(-1.0, 1.0, size=n)
    bpms = np.clip(105.0 + 28.0 * arousals + rng.normal(0.0, 10.0, size=n), 55.0, 175.0)

    # Construct 21-d synthetic features correlated with (V, A) + noise
    proj = rng.normal(0.0, 1.0, size=(2, FEATURE_DIM))
    va_matrix = np.column_stack([valences, arousals])
    raw_features = va_matrix @ proj + rng.normal(0.0, 0.35, size=(n, FEATURE_DIM))
    raw_features[:, 0] = bpms

    norm_features = standardize_and_normalize_features(raw_features)

    n_clusters = min(8, n)
    kmeans = KMeans(n_clusters=n_clusters, random_state=seed, n_init=10)
    clusters = kmeans.fit_predict(norm_features)

    tracks: list[dict[str, Any]] = []
    for idx in range(n):
        tracks.append(
            {
                "track_id": f"sim_{idx:04d}",
                "title": f"SIMULATED Track {idx + 1:03d}",
                "path": None,
                "duration_s": 45.0,
                "bpm": round(float(bpms[idx]), 2),
                "features": [round(float(x), 6) for x in norm_features[idx]],
                "style_cluster": int(clusters[idx]),
                "valence": round(float(valences[idx]), 4),
                "arousal": round(float(arousals[idx]), 4),
                "source": "SIMULATED",
            }
        )
    return tracks


def extract_librosa_features(audio_path: Path) -> tuple[float, np.ndarray, float]:
    """Compute the 21 TRD §9.2 audio features for a single track using librosa."""
    import librosa  # Lazy import so --simulate works without librosa installed

    y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
    duration_s = float(librosa.get_duration(y=y, sr=sr))
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    bpm = float(np.atleast_1d(tempo)[0])

    rms = librosa.feature.rms(y=y)[0]
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
    rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)[0]
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    spectral_flux_mean = float(np.mean(onset_env))
    onsets = librosa.onset.onset_detect(y=y, sr=sr)
    onset_rate = float(len(onsets) / max(duration_s, 1e-6))
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    mfcc_means = np.mean(mfcc, axis=1)
    zcr_mean = float(np.mean(librosa.feature.zero_crossing_rate(y=y)[0]))

    vec = np.concatenate(
        [
            np.array(
                [
                    bpm,
                    float(np.mean(rms)),
                    float(np.std(rms)),
                    float(np.mean(centroid)),
                    float(np.mean(rolloff)),
                    spectral_flux_mean,
                    onset_rate,
                ],
                dtype=np.float64,
            ),
            mfcc_means.astype(np.float64),
            np.array([zcr_mean], dtype=np.float64),
        ]
    )
    return bpm, vec, duration_s


def build_deam_tracks(
    audio_dir: Path,
    annotations_csv: Path,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Extract TRD §9.2 features from real DEAM audio files and annotations."""
    if not audio_dir.is_dir():
        raise FileNotFoundError(f"Audio directory not found: {audio_dir}")
    if not annotations_csv.is_file():
        raise FileNotFoundError(f"Annotations CSV not found: {annotations_csv}")

    rows: list[dict[str, str]] = []
    with annotations_csv.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rows.append(row)

    raw_vecs: list[np.ndarray] = []
    meta: list[dict[str, Any]] = []
    for row in rows:
        song_id = row.get("song_id") or row.get("track_id")
        if not song_id:
            continue
        rel_path = Path(f"{song_id}.mp3")
        full_path = audio_dir / rel_path
        if not full_path.is_file():
            continue
        bpm, vec, duration_s = extract_librosa_features(full_path)
        v_raw = float(row.get("valence_mean", row.get("valence", 5.0)))
        a_raw = float(row.get("arousal_mean", row.get("arousal", 5.0)))
        # Normalize DEAM 1-9 annotations to [-1, 1] per TRD §4.2
        valence = max(-1.0, min(1.0, (v_raw - 5.0) / 4.0))
        arousal = max(-1.0, min(1.0, (a_raw - 5.0) / 4.0))
        genre = row.get("genre")
        raw_vecs.append(vec)
        meta.append(
            {
                "track_id": f"deam_{song_id}",
                "title": row.get("title") or f"DEAM {song_id}",
                "path": str(rel_path),
                "duration_s": round(duration_s, 2),
                "bpm": round(bpm, 2),
                "valence": round(valence, 4),
                "arousal": round(arousal, 4),
                "genre": genre,
            }
        )

    if not meta:
        return []

    norm_features = standardize_and_normalize_features(np.vstack(raw_vecs))
    n_clusters = min(8, len(meta))
    kmeans = KMeans(n_clusters=n_clusters, random_state=seed, n_init=10)
    clusters = kmeans.fit_predict(norm_features)

    tracks: list[dict[str, Any]] = []
    for idx, item in enumerate(meta):
        cluster_val = item["genre"] if item.get("genre") else int(clusters[idx])
        tracks.append(
            {
                "track_id": item["track_id"],
                "title": item["title"],
                "path": item["path"],
                "duration_s": item["duration_s"],
                "bpm": item["bpm"],
                "features": [round(float(x), 6) for x in norm_features[idx]],
                "style_cluster": cluster_val,
                "valence": item["valence"],
                "arousal": item["arousal"],
                "source": "DEAM",
            }
        )
    return tracks


async def upsert_tracks_to_mongo(
    tracks: list[dict[str, Any]],
    mongo_uri: str,
    mongo_db: str,
) -> int:
    """Upsert tracks into MongoDB tracks collection."""
    from motor.motor_asyncio import AsyncIOMotorClient
    from pymongo import ASCENDING

    client = AsyncIOMotorClient(mongo_uri)
    try:
        db = client[mongo_db]
        await db["tracks"].create_index([("track_id", ASCENDING)], unique=True)
        for track in tracks:
            await db["tracks"].update_one(
                {"track_id": track["track_id"]},
                {"$set": track},
                upsert=True,
            )
        return len(tracks)
    finally:
        client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed AURA music catalog into MongoDB")
    parser.add_argument("--simulate", action="store_true", help="Generate SIMULATED tracks")
    parser.add_argument("--n", type=int, default=200, help="Number of simulated tracks")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--audio-dir", type=Path, default=Path("ml/data/music/audio"))
    parser.add_argument(
        "--annotations",
        type=Path,
        default=Path("ml/data/music/annotations.csv"),
    )
    args = parser.parse_args()

    if args.simulate:
        tracks = generate_simulated_tracks(n=args.n, seed=args.seed)
    else:
        tracks = build_deam_tracks(args.audio_dir, args.annotations, seed=args.seed)

    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    mongo_db = os.getenv("MONGO_DB", "aura")
    count = asyncio.run(upsert_tracks_to_mongo(tracks, mongo_uri, mongo_db))
    source_label = "SIMULATED" if args.simulate else "DEAM"
    print(f"Seeded {count} {source_label} tracks into {mongo_db}.tracks")


if __name__ == "__main__":
    main()
