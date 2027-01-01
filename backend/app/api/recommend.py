"""Recommendation, intervention, and track audio endpoints (TRD §13.3)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse

from app.api.deps import get_app_config, get_current_user_id, get_repo
from app.core.config import AuraConfig
from app.core.errors import AppError
from app.core.security import generate_id
from app.db.repositories import AuraRepository
from app.schemas.recommend import (
    InterventionCompleteRequest,
    InterventionCompleteResponse,
    InterventionCreateRequest,
    InterventionCreateResponse,
    RecommendationsResponse,
)
from app.services.feedback import compute_reward, update_preferences
from app.services.recommender import compute_catalog_median_bpm, recommend_tracks
from app.services.state import select_target

router = APIRouter(tags=["recommendations"])

DEFAULT_MUSIC_DIR = Path(__file__).resolve().parents[3] / "ml" / "data" / "music"


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@router.get("/recommendations", response_model=RecommendationsResponse)
async def get_recommendations(
    event_id: str = Query(..., min_length=1),
    n: int | None = Query(default=None, ge=1, le=50),
    user_id: str = Depends(get_current_user_id),
    config: AuraConfig = Depends(get_app_config),
    repo: AuraRepository = Depends(get_repo),
) -> RecommendationsResponse:
    """Return personalized track recommendations for a check-in event."""
    event = await repo.get_emotion_event(event_id, user_id)
    if event is None:
        raise AppError(
            status_code=404,
            code="event_not_found",
            message="Emotion event not found",
        )

    if event.get("safety_flag") == "crisis_language" or event.get("crisis_fallback"):
        raise AppError(
            status_code=403,
            code="safety_override",
            message="Music recommendations are disabled when crisis language is detected",
        )

    fused = event.get("fused") or {}
    valence = float(fused.get("valence", 0.0))
    arousal = float(fused.get("arousal", 0.0))
    state = str(fused.get("state", "ambiguous"))
    target = select_target(state, valence, arousal, config)

    tracks = await repo.list_tracks()
    raw_prefs = await repo.get_preferences(user_id) or {}
    prefs_for_scoring = (
        raw_prefs.get("simulated")
        if bool(event.get("stub", False))
        else raw_prefs
    )
    recent = await repo.list_recent_interventions(
        user_id,
        limit=max(1, config.recommend.recent_exclude),
    )
    recent_track_ids = [
        str(item["track_id"]) for item in recent if item.get("track_id")
    ]

    ranked = recommend_tracks(
        tracks=tracks,
        target_va=(target["valence"], target["arousal"]),
        preferences=prefs_for_scoring,
        recent_track_ids=recent_track_ids,
        config=config,
        n=n,
    )
    return RecommendationsResponse(tracks=ranked)


@router.post("/interventions", response_model=InterventionCreateResponse)
async def create_intervention(
    body: InterventionCreateRequest,
    user_id: str = Depends(get_current_user_id),
    repo: AuraRepository = Depends(get_repo),
) -> InterventionCreateResponse:
    """Create a music intervention linked to a pre check-in event."""
    pre_event = await repo.get_emotion_event(body.pre_event_id, user_id)
    if pre_event is None:
        raise AppError(
            status_code=404,
            code="event_not_found",
            message="Pre check-in event not found",
        )

    if pre_event.get("safety_flag") == "crisis_language" or pre_event.get("crisis_fallback"):
        raise AppError(
            status_code=403,
            code="safety_override",
            message="Interventions are disabled when crisis language is detected",
        )

    if pre_event.get("kind") == "post":
        raise AppError(
            status_code=422,
            code="invalid_event_kind",
            message="A post check-in event cannot start a new intervention",
        )

    track = await repo.get_track(body.track_id)
    if track is None:
        raise AppError(
            status_code=404,
            code="track_not_found",
            message="Track not found",
        )

    is_simulated = bool(pre_event.get("stub", False)) or (
        track.get("source") == "SIMULATED"
    )
    now = datetime.now(UTC)
    intervention_id = generate_id("int")
    doc = {
        "intervention_id": intervention_id,
        "user_id": user_id,
        "pre_event_id": body.pre_event_id,
        "post_event_id": None,
        "track_id": body.track_id,
        "target": body.target,
        "rating": None,
        "delta": {"valence": None, "arousal": None},
        "effective": {"valence": None, "arousal": None},
        "reward": None,
        "started_at": now,
        "completed_at": None,
        "created_at": now,
        "control": body.control,
        "simulated": is_simulated,
    }
    await repo.create_intervention(doc)
    return InterventionCreateResponse(intervention_id=intervention_id)


@router.post(
    "/interventions/{intervention_id}/complete",
    response_model=InterventionCompleteResponse,
)
async def complete_intervention(
    intervention_id: str,
    body: InterventionCompleteRequest,
    user_id: str = Depends(get_current_user_id),
    config: AuraConfig = Depends(get_app_config),
    repo: AuraRepository = Depends(get_repo),
) -> InterventionCompleteResponse:
    """Complete an intervention, compute reward, and update user preferences."""
    intervention = await repo.get_intervention(intervention_id, user_id)
    if intervention is None:
        raise AppError(
            status_code=404,
            code="intervention_not_found",
            message="Intervention not found",
        )
    if intervention.get("completed_at") is not None:
        raise AppError(
            status_code=409,
            code="intervention_already_completed",
            message="Intervention has already been completed",
        )

    if body.post_event_id == intervention["pre_event_id"]:
        raise AppError(
            status_code=422,
            code="invalid_post_event",
            message="post_event_id cannot be the same as pre_event_id",
        )

    pre_event = await repo.get_emotion_event(intervention["pre_event_id"], user_id)
    post_event = await repo.get_emotion_event(body.post_event_id, user_id)
    if pre_event is None or post_event is None:
        raise AppError(
            status_code=404,
            code="event_not_found",
            message="Pre or post check-in event not found",
        )

    if (
        pre_event.get("safety_flag") == "crisis_language"
        or pre_event.get("crisis_fallback")
        or post_event.get("safety_flag") == "crisis_language"
        or post_event.get("crisis_fallback")
    ):
        raise AppError(
            status_code=403,
            code="safety_override",
            message="Reward optimization is disabled when crisis language is detected",
        )

    if post_event.get("kind") != "post" or post_event.get("intervention_id") != intervention_id:
        raise AppError(
            status_code=422,
            code="invalid_post_event",
            message="post_event_id must reference a post check-in linked to this intervention",
        )

    if await repo.is_post_event_used(body.post_event_id, user_id):
        raise AppError(
            status_code=409,
            code="event_already_used",
            message="post_event_id has already been used for an intervention",
        )

    pre_ts = pre_event.get("ts")
    post_ts = post_event.get("ts")
    started_at = intervention.get("started_at")
    if isinstance(post_ts, datetime) and isinstance(pre_ts, datetime):
        if _to_utc(post_ts) < _to_utc(pre_ts):
            raise AppError(
                status_code=422,
                code="invalid_event_order",
                message="Post check-in timestamp cannot precede pre check-in",
            )
    if isinstance(post_ts, datetime) and isinstance(started_at, datetime):
        if _to_utc(post_ts) < _to_utc(started_at):
            raise AppError(
                status_code=422,
                code="invalid_event_order",
                message="Post check-in timestamp cannot precede intervention start",
            )

    pre_fused = pre_event.get("fused") or {}
    post_fused = post_event.get("fused") or {}
    target = intervention.get("target") or {}
    pre_va = (float(pre_fused.get("valence", 0.0)), float(pre_fused.get("arousal", 0.0)))
    post_va = (
        float(post_fused.get("valence", 0.0)),
        float(post_fused.get("arousal", 0.0)),
    )
    target_va = (float(target.get("valence", 0.0)), float(target.get("arousal", 0.0)))

    breakdown = compute_reward(body.rating, pre_va, post_va, target_va, config)

    track = await repo.get_track(intervention["track_id"])
    is_simulated = bool(
        intervention.get("simulated", False)
        or pre_event.get("stub", False)
        or post_event.get("stub", False)
        or (track and track.get("source") == "SIMULATED")
    )

    now = datetime.now(UTC)
    updated = await repo.complete_intervention_if_pending(
        intervention_id=intervention_id,
        user_id=user_id,
        completion_fields={
            "post_event_id": body.post_event_id,
            "rating": body.rating,
            "delta": breakdown["delta"],
            "effective": breakdown["effective"],
            "reward": breakdown["reward"],
            "completed_at": now,
            "simulated": is_simulated,
        },
    )
    if not updated:
        raise AppError(
            status_code=409,
            code="intervention_already_completed",
            message="Intervention has already been completed",
        )

    tracks = await repo.list_tracks()
    median_bpm = compute_catalog_median_bpm(tracks)
    track_bpm = float(track.get("bpm", median_bpm)) if track else median_bpm
    style_cluster = track.get("style_cluster", 0) if track else 0

    prefs_doc = await repo.get_preferences(user_id) or {}
    if is_simulated:
        # Keep genuine user preferences uncontaminated by stub/simulated interventions
        sim_bucket = prefs_doc.get("simulated") or {
            "affinity": {str(i): config.preference.affinity_init for i in range(8)},
            "bpm_pref": None,
            "bpm_tol": config.preference.bpm_tol,
            "track_penalty": {},
            "step": 0,
            "recent_rewards": [],
        }
        new_sim = update_preferences(
            prefs=sim_bucket,
            reward=breakdown["reward"],
            style_cluster=style_cluster,
            track_id=str(intervention["track_id"]),
            track_bpm=track_bpm,
            catalog_median_bpm=median_bpm,
            config=config,
        )
        await repo.update_preferences(
            user_id,
            {
                "simulated": {
                    "affinity": new_sim["affinity"],
                    "bpm_pref": new_sim["bpm_pref"],
                    "bpm_tol": sim_bucket.get("bpm_tol", config.preference.bpm_tol),
                    "track_penalty": new_sim["track_penalty"],
                    "step": new_sim["step"],
                    "recent_rewards": new_sim["recent_rewards"],
                }
            },
        )
    else:
        new_prefs = update_preferences(
            prefs=prefs_doc,
            reward=breakdown["reward"],
            style_cluster=style_cluster,
            track_id=str(intervention["track_id"]),
            track_bpm=track_bpm,
            catalog_median_bpm=median_bpm,
            config=config,
        )
        await repo.update_preferences(
            user_id,
            {
                "affinity": new_prefs["affinity"],
                "bpm_pref": new_prefs["bpm_pref"],
                "track_penalty": new_prefs["track_penalty"],
                "step": new_prefs["step"],
                "recent_rewards": new_prefs["recent_rewards"],
            },
        )

    return InterventionCompleteResponse(
        delta=breakdown["delta"],
        effective=breakdown["effective"],
        reward=breakdown["reward"],
        helped=breakdown["helped"],
        simulated=is_simulated,
    )


@router.get("/tracks/{track_id}/audio")
async def get_track_audio(
    track_id: str,
    request: Request,
    repo: AuraRepository = Depends(get_repo),
) -> FileResponse:
    """Stream an authorized local catalog audio file (never simulated tracks)."""
    track = await repo.get_track(track_id)
    if track is None:
        raise AppError(
            status_code=404,
            code="track_not_found",
            message="Track not found",
        )

    rel_path = track.get("path")
    if track.get("source") == "SIMULATED" or not rel_path:
        raise AppError(
            status_code=404,
            code="audio_not_available",
            message="Playable audio is not available for simulated or unbacked tracks",
        )

    music_root = Path(
        getattr(request.app.state, "music_dir", DEFAULT_MUSIC_DIR)
    ).resolve()
    candidate = (music_root / str(rel_path)).resolve()

    if not candidate.is_relative_to(music_root):
        raise AppError(
            status_code=403,
            code="invalid_audio_path",
            message="Track audio path escapes the configured music directory",
        )
    if not candidate.is_file():
        raise AppError(
            status_code=404,
            code="audio_not_available",
            message="Track audio file not found on disk",
        )

    return FileResponse(path=candidate, media_type="audio/mpeg")
