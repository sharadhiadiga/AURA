"""Safety rules: crisis-language detection and persistent-negative check (TRD §12)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, TypedDict

from app.core.config import DEFAULT_CONFIG_PATH, AuraConfig

_NON_ALNUM_RE = re.compile(r"[^\w\s]+", flags=re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")


class SupportResources(TypedDict):
    """Non-clinical support notice and region-configured helplines."""

    notice: str
    global_resources: list[str]
    regional_resources: list[str]


class SafetyEvaluation(TypedDict):
    """Result of evaluating safety rules for a check-in."""

    flag: Literal["crisis_language", "persistent_negative"] | None
    show_support: bool
    block_music: bool
    resources: SupportResources | None


def normalize_text(text: str) -> str:
    """Lowercase text and normalize punctuation/whitespace for keyword matching."""
    cleaned = _NON_ALNUM_RE.sub(" ", text.lower().replace("_", " "))
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def _resolve_keywords_path(config: AuraConfig) -> Path:
    raw = Path(config.safety.crisis_keywords_file)
    if raw.is_absolute():
        return raw
    return DEFAULT_CONFIG_PATH.parent / raw


@lru_cache(maxsize=4)
def _load_keywords_from_path(path_str: str) -> tuple[str, ...]:
    path = Path(path_str)
    if not path.is_file():
        raise FileNotFoundError(f"Crisis keywords file not found: {path}")

    keywords: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        norm = normalize_text(stripped)
        if norm:
            keywords.append(norm)
    return tuple(keywords)


def load_crisis_keywords(config: AuraConfig) -> tuple[str, ...]:
    """Load normalized crisis keywords from the path in AuraConfig."""
    return _load_keywords_from_path(str(_resolve_keywords_path(config)))


def check_crisis_language(
    text: str | None,
    config: AuraConfig,
    keywords: Sequence[str] | None = None,
) -> bool:
    """Return True if normalized text matches any configured crisis phrase."""
    if text is None:
        return False
    norm_text = normalize_text(text)
    if not norm_text:
        return False

    phrase_list = (
        tuple(normalize_text(k) for k in keywords if normalize_text(k))
        if keywords is not None
        else load_crisis_keywords(config)
    )
    for phrase in phrase_list:
        pattern = rf"\b{re.escape(phrase)}\b"
        if re.search(pattern, norm_text):
            return True
    return False


def get_support_resources(
    region: str | None,
    config: AuraConfig,
) -> SupportResources:
    """Return non-clinical notice and configured global/regional resources."""
    resources = config.safety.resources
    global_list = list(resources.get("GLOBAL", []))
    region_key = (region or "").strip().upper()
    regional_list = (
        list(resources.get(region_key, []))
        if region_key and region_key != "GLOBAL"
        else []
    )
    return {
        "notice": "AURA is not a medical service and is not a crisis service.",
        "global_resources": global_list,
        "regional_resources": regional_list,
    }


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def check_persistent_negative(
    events: Sequence[Mapping[str, Any]],
    config: AuraConfig,
    *,
    now: datetime | None = None,
    last_shown_at: datetime | None = None,
) -> bool:
    """Check TRD §12.2 persistent-negative pattern with cooldown."""
    pn = config.safety.persistent_negative
    current_time = _to_utc(now) if now is not None else datetime.now(UTC)

    if last_shown_at is not None:
        cooldown_delta = timedelta(days=pn.cooldown_days)
        if (current_time - _to_utc(last_shown_at)) < cooldown_delta:
            return False

    window_start = current_time - timedelta(days=pn.days)
    neg_v_threshold = config.states.stress.v_max

    valences: list[float] = []
    for event in events:
        ts_raw = event.get("ts")
        if not isinstance(ts_raw, datetime):
            continue
        ts = _to_utc(ts_raw)
        if ts < window_start or ts > current_time:
            continue

        fused = event.get("fused")
        if not isinstance(fused, Mapping):
            continue
        val = fused.get("valence")
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            valences.append(float(val))

    if len(valences) < pn.min_checkins:
        return False

    frac_neg = sum(1 for v in valences if v < neg_v_threshold) / len(valences)
    mean_val = sum(valences) / len(valences)
    return frac_neg >= pn.frac_neg_v or mean_val < pn.mean_v


def evaluate_safety(
    text: str | None,
    events: Sequence[Mapping[str, Any]],
    region: str | None,
    config: AuraConfig,
    *,
    now: datetime | None = None,
    last_persistent_alert_at: datetime | None = None,
) -> SafetyEvaluation:
    """Evaluate safety rules; crisis language overrides music/recommendations."""
    if check_crisis_language(text, config):
        return {
            "flag": "crisis_language",
            "show_support": True,
            "block_music": True,
            "resources": get_support_resources(region, config),
        }

    if check_persistent_negative(
        events,
        config,
        now=now,
        last_shown_at=last_persistent_alert_at,
    ):
        return {
            "flag": "persistent_negative",
            "show_support": True,
            "block_music": False,
            "resources": get_support_resources(region, config),
        }

    return {
        "flag": None,
        "show_support": False,
        "block_music": False,
        "resources": None,
    }
