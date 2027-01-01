"""History, dashboard insights, and anonymized research CSV export (TRD §13.4)."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from app.services.calibration import is_genuine_event

DASHBOARD_STATES: tuple[str, ...] = ("stress", "calm", "focus", "fatigue", "ambiguous")


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _sanitize_csv_cell(val: Any) -> Any:
    if val is None:
        return ""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{val}"
    return val


def build_history_items(events: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Format emotion events for GET /v1/history without raw media."""
    items: list[dict[str, Any]] = []
    for evt in events:
        fused = dict(evt.get("fused") or {})
        state = str(fused.get("state", "ambiguous"))
        items.append(
            {
                "event_id": str(evt.get("event_id", "")),
                "session_id": str(evt.get("session_id", "")),
                "ts": _to_utc(evt["ts"]).isoformat()
                if isinstance(evt.get("ts"), datetime)
                else str(evt.get("ts", "")),
                "kind": str(evt.get("kind", "standalone")),
                "intervention_id": evt.get("intervention_id"),
                "fused": {
                    "valence": float(fused.get("valence", 0.0)),
                    "arousal": float(fused.get("arousal", 0.0)),
                    "state": state,
                    "state_confidence": float(fused.get("state_confidence", 0.0)),
                    "ambiguous": bool(fused.get("ambiguous", state == "ambiguous")),
                },
                "weights": dict(evt.get("weights") or {}),
                "self_report": dict(evt.get("self_report") or {"valence": None, "arousal": None}),
                "safety_flag": evt.get("safety_flag"),
                "stub": bool(evt.get("stub", False)),
                "crisis_fallback": bool(evt.get("crisis_fallback", False)),
                "text_stored": evt.get("text_stored"),
            }
        )
    return items


def build_insights(
    events: Sequence[Mapping[str, Any]],
    interventions: Sequence[Mapping[str, Any]],
    tracks_by_id: Mapping[str, Mapping[str, Any]],
    *,
    trend_days: int = 7,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute dashboard insights strictly from genuine (non-stub, non-fallback) data."""
    current_time = _to_utc(now) if now is not None else datetime.now(UTC)

    genuine_events = [evt for evt in events if is_genuine_event(evt)]
    simulated_events_excluded = sum(1 for evt in events if bool(evt.get("stub", False)))
    crisis_fallback_events_excluded = sum(
        1 for evt in events if bool(evt.get("crisis_fallback", False))
    )

    counts = {state: 0 for state in DASHBOARD_STATES}
    for evt in genuine_events:
        fused = evt.get("fused") or {}
        state = str(fused.get("state", "ambiguous"))
        if state not in counts:
            state = "ambiguous"
        counts[state] += 1

    total_genuine = len(genuine_events)
    state_distribution = {
        state: {
            "count": counts[state],
            "fraction": round(counts[state] / total_genuine, 4) if total_genuine > 0 else 0.0,
        }
        for state in DASHBOARD_STATES
    }

    # 7-day UTC daily stress trend
    today = current_time.date()
    day_keys = [
        (today - timedelta(days=offset)).isoformat()
        for offset in range(trend_days - 1, -1, -1)
    ]
    by_day: dict[str, list[Mapping[str, Any]]] = {d: [] for d in day_keys}
    for evt in genuine_events:
        ts_raw = evt.get("ts")
        if not isinstance(ts_raw, datetime):
            continue
        day_str = _to_utc(ts_raw).date().isoformat()
        if day_str in by_day:
            by_day[day_str].append(evt)

    stress_trend_7d: list[dict[str, Any]] = []
    for day_str in day_keys:
        day_evts = by_day[day_str]
        n_day = len(day_evts)
        stress_n = sum(
            1 for e in day_evts if str((e.get("fused") or {}).get("state")) == "stress"
        )
        mean_v = (
            round(
                sum(float((e.get("fused") or {}).get("valence", 0.0)) for e in day_evts)
                / n_day,
                4,
            )
            if n_day > 0
            else None
        )
        mean_a = (
            round(
                sum(float((e.get("fused") or {}).get("arousal", 0.0)) for e in day_evts)
                / n_day,
                4,
            )
            if n_day > 0
            else None
        )
        stress_trend_7d.append(
            {
                "date": day_str,
                "total_count": n_day,
                "stress_count": stress_n,
                "stress_rate": round(stress_n / n_day, 4) if n_day > 0 else 0.0,
                "mean_valence": mean_v,
                "mean_arousal": mean_a,
            }
        )

    # Genuine completed interventions -> top clusters by mean reward
    cluster_rewards: dict[str, list[float]] = defaultdict(list)
    cluster_ratings: dict[str, list[int]] = defaultdict(list)
    genuine_interventions_out: list[dict[str, Any]] = []
    simulated_interventions_excluded = 0

    for item in interventions:
        is_sim = bool(item.get("simulated", False))
        track_id = str(item.get("track_id", ""))
        track = tracks_by_id.get(track_id) or {}
        if track.get("source") == "SIMULATED":
            is_sim = True

        if is_sim:
            simulated_interventions_excluded += 1
            continue

        cluster = track.get("style_cluster", "unknown")
        cluster_key = str(cluster)
        reward_val = item.get("reward")
        rating_val = item.get("rating")
        completed_at = item.get("completed_at")

        if (
            completed_at is not None
            and isinstance(reward_val, (int, float))
            and not isinstance(reward_val, bool)
        ):
            cluster_rewards[cluster_key].append(float(reward_val))
            if isinstance(rating_val, int) and not isinstance(rating_val, bool):
                cluster_ratings[cluster_key].append(rating_val)

        genuine_interventions_out.append(
            {
                "intervention_id": str(item.get("intervention_id", "")),
                "track_id": track_id,
                "track_title": str(track.get("title", track_id)),
                "style_cluster": cluster,
                "pre_event_id": str(item.get("pre_event_id", "")),
                "post_event_id": item.get("post_event_id"),
                "target": dict(item.get("target") or {}),
                "rating": rating_val,
                "delta": dict(item.get("delta") or {"valence": None, "arousal": None}),
                "effective": dict(
                    item.get("effective") or {"valence": None, "arousal": None}
                ),
                "reward": float(reward_val) if reward_val is not None else None,
                "helped": (float(reward_val) > 0.0) if reward_val is not None else None,
                "control": bool(item.get("control", False)),
                "simulated": False,
                "started_at": _to_utc(item["started_at"]).isoformat()
                if isinstance(item.get("started_at"), datetime)
                else str(item.get("started_at", "")),
                "completed_at": _to_utc(completed_at).isoformat()
                if isinstance(completed_at, datetime)
                else None,
            }
        )

    top_clusters: list[dict[str, Any]] = []
    for cluster_key, rewards in cluster_rewards.items():
        ratings = cluster_ratings.get(cluster_key, [])
        top_clusters.append(
            {
                "style_cluster": int(cluster_key) if cluster_key.isdigit() else cluster_key,
                "count": len(rewards),
                "mean_reward": round(sum(rewards) / len(rewards), 4),
                "mean_rating": round(sum(ratings) / len(ratings), 4) if ratings else None,
            }
        )

    top_clusters.sort(
        key=lambda c: (-c["mean_reward"], -c["count"], str(c["style_cluster"]))
    )

    return {
        "total_events": total_genuine,
        "simulated_events_excluded": simulated_events_excluded,
        "crisis_fallback_events_excluded": crisis_fallback_events_excluded,
        "simulated_interventions_excluded": simulated_interventions_excluded,
        "state_distribution": state_distribution,
        "stress_trend_7d": stress_trend_7d,
        "top_clusters": top_clusters,
        "interventions": genuine_interventions_out,
    }


EXPORT_COLUMNS: tuple[str, ...] = (
    "event_seq",
    "ts_hour_utc",
    "kind",
    "state",
    "valence",
    "arousal",
    "state_confidence",
    "ambiguous",
    "self_report_valence",
    "self_report_arousal",
    "safety_flag",
    "modalities_active",
    "linked_intervention_seq",
    "track_style_cluster",
    "control",
    "rating",
    "delta_valence",
    "delta_arousal",
    "effective_valence",
    "effective_arousal",
    "reward",
    "helped",
)


def build_research_export_csv(
    events: Sequence[Mapping[str, Any]],
    interventions: Sequence[Mapping[str, Any]],
    tracks_by_id: Mapping[str, Mapping[str, Any]],
) -> str:
    """Build CSV export excluding direct identifiers, raw text, raw media, and stubs."""
    genuine_interventions: list[Mapping[str, Any]] = []
    int_seq_by_id: dict[str, int] = {}
    int_by_id: dict[str, Mapping[str, Any]] = {}

    for item in interventions:
        if bool(item.get("simulated", False)):
            continue
        track = tracks_by_id.get(str(item.get("track_id", ""))) or {}
        if track.get("source") == "SIMULATED":
            continue
        seq = len(genuine_interventions) + 1
        int_id = str(item.get("intervention_id", ""))
        genuine_interventions.append(item)
        if int_id:
            int_seq_by_id[int_id] = seq
            int_by_id[int_id] = item

    # Also index by pre_event_id and post_event_id for genuine interventions
    int_by_event_id: dict[str, Mapping[str, Any]] = {}
    for item in genuine_interventions:
        for key in ("pre_event_id", "post_event_id"):
            eid = item.get(key)
            if isinstance(eid, str) and eid:
                int_by_event_id[eid] = item

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(EXPORT_COLUMNS)

    event_seq = 0
    for evt in events:
        if not is_genuine_event(evt):
            continue
        event_seq += 1
        fused = evt.get("fused") or {}
        sr = evt.get("self_report") or {}
        weights = evt.get("weights") or {}
        modalities_active = "|".join(sorted(weights.keys()))

        ts_raw = evt.get("ts")
        if isinstance(ts_raw, datetime):
            ts_hour = _to_utc(ts_raw).strftime("%Y-%m-%dT%H:00:00Z")
        else:
            ts_hour = ""

        evt_id = str(evt.get("event_id", ""))
        linked_int = int_by_event_id.get(evt_id)
        if linked_int is None and isinstance(evt.get("intervention_id"), str):
            linked_int = int_by_id.get(evt["intervention_id"])

        linked_seq: int | str = ""
        track_cluster: int | str = ""
        control: bool | str = ""
        rating: int | str = ""
        dv: float | str = ""
        da: float | str = ""
        ev: float | str = ""
        ea: float | str = ""
        reward: float | str = ""
        helped: bool | str = ""

        if linked_int is not None:
            linked_id = str(linked_int.get("intervention_id", ""))
            linked_seq = int_seq_by_id.get(linked_id, "")
            track = tracks_by_id.get(str(linked_int.get("track_id", ""))) or {}
            track_cluster = track.get("style_cluster", "")
            control = bool(linked_int.get("control", False))
            if linked_int.get("rating") is not None:
                rating = linked_int["rating"]
            delta = linked_int.get("delta") or {}
            eff = linked_int.get("effective") or {}
            if delta.get("valence") is not None:
                dv = delta["valence"]
            if delta.get("arousal") is not None:
                da = delta["arousal"]
            if eff.get("valence") is not None:
                ev = eff["valence"]
            if eff.get("arousal") is not None:
                ea = eff["arousal"]
            if linked_int.get("reward") is not None:
                reward = linked_int["reward"]
                helped = float(reward) > 0.0

        state = str(fused.get("state", "ambiguous"))
        row = [
            event_seq,
            ts_hour,
            str(evt.get("kind", "standalone")),
            state,
            fused.get("valence", ""),
            fused.get("arousal", ""),
            fused.get("state_confidence", ""),
            bool(fused.get("ambiguous", state == "ambiguous")),
            sr.get("valence") if sr.get("valence") is not None else "",
            sr.get("arousal") if sr.get("arousal") is not None else "",
            evt.get("safety_flag") or "",
            modalities_active,
            linked_seq,
            track_cluster,
            control,
            rating,
            dv,
            da,
            ev,
            ea,
            reward,
            helped,
        ]
        writer.writerow([_sanitize_csv_cell(cell) for cell in row])

    return buf.getvalue()
