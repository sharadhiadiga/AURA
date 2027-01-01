"""Unit tests for safety rules: crisis language and persistent-negative detection (TRD §12, §17.1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.core.config import get_config
from app.services.safety import (
    check_crisis_language,
    check_persistent_negative,
    evaluate_safety,
    get_support_resources,
    load_crisis_keywords,
)


def _make_event(ts: datetime, valence: float) -> dict:
    return {"ts": ts, "fused": {"valence": valence}}


def test_crisis_keywords_loaded_from_config() -> None:
    cfg = get_config()
    keywords = load_crisis_keywords(cfg)
    assert len(keywords) > 0
    assert "kill myself" in keywords


@pytest.mark.parametrize(
    "text",
    [
        "I want to kill myself",
        "I WANT TO KILL MYSELF!!!",
        "  thinking about   SELF-HARM... ",
        "No reason to live anymore.",
        "I feel like I want to end\nmy   life.",
    ],
)
def test_crisis_phrases_trigger(text: str) -> None:
    cfg = get_config()
    assert check_crisis_language(text, cfg) is True


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "   \t\n ",
        "I had a stressful day at work and feel tired.",
        "I killed it in my presentation today!",
        "This deadline is exhausting me.",
    ],
)
def test_ordinary_and_missing_text_do_not_trigger(text: str | None) -> None:
    cfg = get_config()
    assert check_crisis_language(text, cfg) is False


def test_support_resources_from_config() -> None:
    cfg = get_config()
    res_in = get_support_resources("in", cfg)
    assert "not a medical service" in res_in["notice"]
    assert res_in["global_resources"] == cfg.safety.resources["GLOBAL"]
    assert res_in["regional_resources"] == cfg.safety.resources["IN"]

    res_unknown = get_support_resources("XX", cfg)
    assert res_unknown["global_resources"] == cfg.safety.resources["GLOBAL"]
    assert res_unknown["regional_resources"] == []


def test_persistent_negative_positive_and_minimum_checkins() -> None:
    cfg = get_config()
    now = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)

    # 8 positive check-ins -> False
    positive_history = [
        _make_event(now - timedelta(hours=i * 6), 0.3) for i in range(8)
    ]
    assert check_persistent_negative(positive_history, cfg, now=now) is False

    # Only 7 negative check-ins (< min_checkins=8) -> False
    too_few = [_make_event(now - timedelta(hours=i * 6), -0.8) for i in range(7)]
    assert check_persistent_negative(too_few, cfg, now=now) is False


def test_persistent_negative_triggers_by_fraction_and_mean() -> None:
    cfg = get_config()
    now = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)

    # 5 of 8 = 62.5% (>= 0.6) with V=-0.15 (< -0.1), mean = -0.056 (> -0.3) -> triggers via fraction
    frac_events = [
        _make_event(now - timedelta(hours=i), -0.15 if i < 5 else 0.1)
        for i in range(8)
    ]
    assert check_persistent_negative(frac_events, cfg, now=now) is True

    # 4 of 8 = 50% (< 0.6) at -0.9, rest at 0.0 -> mean = -0.45 (< -0.3) -> triggers via mean
    mean_events = [
        _make_event(now - timedelta(hours=i), -0.9 if i < 4 else 0.0)
        for i in range(8)
    ]
    assert check_persistent_negative(mean_events, cfg, now=now) is True


def test_persistent_negative_date_boundaries_and_timezones() -> None:
    cfg = get_config()
    ist = timezone(timedelta(hours=5, minutes=30))
    now_utc = datetime(2027, 1, 10, 12, 0, tzinfo=UTC)

    # 7 negative events inside window (IST timestamps) + 1 event 7 days & 1 second ago (outside)
    events = [
        _make_event(now_utc.astimezone(ist) - timedelta(days=i), -0.6)
        for i in range(7)
    ]
    events.append(_make_event(now_utc - timedelta(days=7, seconds=1), -0.9))
    assert check_persistent_negative(events, cfg, now=now_utc) is False

    # Adding an 8th event right at the 7-day boundary brings count to 8 -> True
    events.append(_make_event(now_utc - timedelta(days=7), -0.6))
    assert check_persistent_negative(events, cfg, now=now_utc) is True


def test_persistent_negative_cooldown() -> None:
    cfg = get_config()
    now = datetime(2027, 1, 10, 12, 0, tzinfo=UTC)
    neg_events = [_make_event(now - timedelta(hours=i), -0.7) for i in range(8)]

    # Cooldown active (2 days ago < 3 days) -> False
    assert (
        check_persistent_negative(
            neg_events,
            cfg,
            now=now,
            last_shown_at=now - timedelta(days=2),
        )
        is False
    )

    # Cooldown expired (3 days + 1 min ago) -> True
    assert (
        check_persistent_negative(
            neg_events,
            cfg,
            now=now,
            last_shown_at=now - timedelta(days=3, minutes=1),
        )
        is True
    )


def test_evaluate_safety_crisis_overrides_everything() -> None:
    cfg = get_config()
    now = datetime(2027, 1, 10, 12, 0, tzinfo=UTC)
    neg_events = [_make_event(now - timedelta(hours=i), -0.7) for i in range(8)]

    # Crisis takes precedence over persistent_negative and blocks music
    crisis_eval = evaluate_safety(
        "I want to kill myself",
        neg_events,
        "IN",
        cfg,
        now=now,
    )
    assert crisis_eval["flag"] == "crisis_language"
    assert crisis_eval["show_support"] is True
    assert crisis_eval["block_music"] is True
    assert crisis_eval["resources"] is not None

    # Ordinary text with persistent negative -> persistent_negative, does not block music
    pn_eval = evaluate_safety(
        "Just feeling down lately",
        neg_events,
        "IN",
        cfg,
        now=now,
    )
    assert pn_eval["flag"] == "persistent_negative"
    assert pn_eval["show_support"] is True
    assert pn_eval["block_music"] is False

    # Ordinary text + healthy history -> clear
    ok_eval = evaluate_safety("Feeling okay today", [], "IN", cfg, now=now)
    assert ok_eval == {
        "flag": None,
        "show_support": False,
        "block_music": False,
        "resources": None,
    }
