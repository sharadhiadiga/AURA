"""Part 6 end-to-end integration tests using synthetic models and FakeDatabase."""

from __future__ import annotations

import csv
import io
import json
import logging
import sys
import tempfile
import threading
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.inference.base import ModalityResult
from app.inference.face import FaceModel, ModelUnavailableError
from app.inference.registry import ModelRegistry
from app.inference.speech import SpeechModel
from app.inference.text import TextModel
from app.main import create_app
from tests.fake_db import FakeDatabase

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from seed_tracks import generate_simulated_tracks  # noqa: E402


class _MockModalityModel:
    """Thread-safe deterministic synthetic ModalityModel for Part 6 integration tests."""

    def __init__(
        self,
        name: str,
        fn: Any,
        *,
        is_available: bool = True,
        allow_stub: bool = False,
    ) -> None:
        self.name = name
        self._fn = fn
        self.is_available = is_available
        self.allow_stub = allow_stub
        self.active_calls = 0
        self.max_seen_concurrency = 0
        self._counter_lock = threading.Lock()

    def predict(self, payload: Any) -> ModalityResult | None:
        with self._counter_lock:
            self.active_calls += 1
            if self.active_calls > self.max_seen_concurrency:
                self.max_seen_concurrency = self.active_calls
        try:
            return self._fn(payload)
        finally:
            with self._counter_lock:
                self.active_calls -= 1


def _probs_for(label: str, confidence: float = 0.85) -> list[float]:
    labels = [
        "neutral",
        "happy",
        "sad",
        "angry",
        "fear",
        "disgust",
        "surprise",
        "calm",
    ]
    rem = (1.0 - confidence) / (len(labels) - 1)
    return [confidence if lbl == label else rem for lbl in labels]


def _make_deam_catalog(n: int = 20) -> list[dict[str, Any]]:
    tracks = generate_simulated_tracks(n=n, seed=77)
    for idx, t in enumerate(tracks):
        t["track_id"] = f"deam_{idx:04d}"
        t["title"] = f"DEAM Track {idx}"
        t["source"] = "DEAM"
        t["path"] = f"deam_{idx:04d}.mp3"
    return tracks


def _make_registry(
    *,
    face_fn: Any = None,
    speech_fn: Any = None,
    text_fn: Any = None,
    max_concurrent: int = 2,
) -> ModelRegistry:
    default_stress = lambda _: {  # noqa: E731
        "probs": _probs_for("angry", 0.85),
        "confidence": 0.85,
        "extra": {},
    }
    return ModelRegistry(
        face=_MockModalityModel("face", face_fn or default_stress),
        speech=_MockModalityModel("speech", speech_fn or default_stress),
        text=_MockModalityModel("text", text_fn or default_stress),
        allow_stub=False,
        max_concurrent_inference=max_concurrent,
    )


def _start_user(
    client: TestClient,
    *,
    camera: bool = True,
    microphone: bool = True,
    text: bool = True,
    store_text: bool = False,
    research_use: bool = False,
) -> tuple[str, str]:
    resp = client.post(
        "/v1/auth/start",
        json={
            "age_confirmed_18_plus": True,
            "consents": {
                "camera": camera,
                "microphone": microphone,
                "text": text,
                "behavior": False,
                "store_text": store_text,
                "research_use": research_use,
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    return data["user_id"], data["token"]


def test_startup_refuses_missing_artifacts_and_never_silently_enables_stub(
    tmp_path: Path,
) -> None:
    db = FakeDatabase()
    registry = ModelRegistry(
        face=FaceModel(weights_path=tmp_path / "missing_face.pt", allow_stub=False),
        speech=SpeechModel(weights_path=tmp_path / "missing_speech.pt", allow_stub=False),
        text=TextModel(weights_dir=tmp_path / "missing_text", allow_stub=False),
        calibration_path=tmp_path / "missing_cal.json",
        allow_stub=False,
    )
    with pytest.raises(ModelUnavailableError, match="missing_cal.json"):
        registry.load_all()

    app = create_app(db_override=db, allow_stub=False)
    with pytest.raises(ModelUnavailableError):
        with TestClient(app):
            pass


def test_full_closed_loop_genuine_workflow_history_insights_and_export(
    caplog: pytest.LogCaptureFixture,
) -> None:
    db = FakeDatabase()
    db["tracks"].docs.extend(_make_deam_catalog(20))

    mode_state = {"phase": "pre"}

    def _face_fn(frames: list[bytes]) -> ModalityResult | None:
        if not frames:
            return None
        if mode_state["phase"] == "pre":
            return {"probs": _probs_for("angry", 0.85), "confidence": 0.85, "extra": {"va": [-0.5, 0.7]}}
        return {"probs": _probs_for("calm", 0.88), "confidence": 0.88, "extra": {"va": [0.5, -0.3]}}

    def _speech_fn(audio: bytes | None) -> ModalityResult | None:
        if not audio:
            return None
        if mode_state["phase"] == "pre":
            return {"probs": _probs_for("fear", 0.80), "confidence": 0.80, "extra": {}}
        return {"probs": _probs_for("calm", 0.82), "confidence": 0.82, "extra": {}}

    def _text_fn(txt: str | None) -> ModalityResult | None:
        if not txt or not txt.strip():
            return None
        if mode_state["phase"] == "pre":
            return {"probs": _probs_for("angry", 0.86), "confidence": 0.86, "extra": {}}
        return {"probs": _probs_for("happy", 0.84), "confidence": 0.84, "extra": {}}

    registry = _make_registry(face_fn=_face_fn, speech_fn=_speech_fn, text_fn=_text_fn)
    app = create_app(db_override=db, models_override=registry)

    raw_frame_marker = b"RAW_JPEG_SECRET_BYTES"
    raw_audio_marker = b"RAW_WAV_SECRET_BYTES"

    with caplog.at_level(logging.DEBUG):
        with TestClient(app) as client:
            user_id, token = _start_user(
                client,
                camera=True,
                microphone=True,
                text=True,
                store_text=False,
                research_use=False,
            )
            headers = {"Authorization": f"Bearer {token}"}

            # 1. Pre check-in (multimodal + self_report)
            pre_resp = client.post(
                "/v1/checkin",
                headers=headers,
                data={
                    "kind": "pre",
                    "text": "I feel overwhelmed by deadlines",
                    "self_report": json.dumps({"valence": -0.5, "arousal": 0.6}),
                },
                files=[
                    ("frames", ("f1.jpg", raw_frame_marker, "image/jpeg")),
                    ("audio", ("a.wav", raw_audio_marker, "audio/wav")),
                ],
            )
            assert pre_resp.status_code == 200
            pre = pre_resp.json()
            assert pre["stub"] is False
            assert pre["fused"]["state"] == "stress"
            assert pre["target"]["mode"] == "regulate"
            assert pre["target"]["state"] == "calm"
            assert sum(pre["weights"].values()) == pytest.approx(1.0, abs=1e-4)
            assert pre["safety"] == {"flag": None, "show_support": False}

            # Verify no raw media or unconsented text persisted or logged
            evt_doc = db["emotion_events"].docs[0]
            assert evt_doc["text_stored"] is None
            serialized_db = repr(db["emotion_events"].docs)
            assert "RAW_JPEG_SECRET_BYTES" not in serialized_db
            assert "RAW_WAV_SECRET_BYTES" not in serialized_db
            assert "RAW_JPEG_SECRET_BYTES" not in caplog.text
            assert "RAW_WAV_SECRET_BYTES" not in caplog.text
            assert "overwhelmed by deadlines" not in caplog.text

            # 2. Recommendations
            rec_resp = client.get(
                f"/v1/recommendations?event_id={pre['event_id']}&n=5",
                headers=headers,
            )
            assert rec_resp.status_code == 200
            tracks = rec_resp.json()["tracks"]
            assert len(tracks) == 5
            chosen = tracks[0]

            # 3. Create intervention
            int_resp = client.post(
                "/v1/interventions",
                headers=headers,
                json={
                    "pre_event_id": pre["event_id"],
                    "track_id": chosen["track_id"],
                    "target": pre["target"],
                },
            )
            assert int_resp.status_code == 200
            intervention_id = int_resp.json()["intervention_id"]

            # 4. Post check-in
            mode_state["phase"] = "post"
            post_resp = client.post(
                "/v1/checkin",
                headers=headers,
                data={
                    "kind": "post",
                    "intervention_id": intervention_id,
                    "text": "much calmer now",
                },
                files=[
                    ("frames", ("f2.jpg", b"POST_FRAME", "image/jpeg")),
                    ("audio", ("a2.wav", b"POST_WAV", "audio/wav")),
                ],
            )
            assert post_resp.status_code == 200
            post = post_resp.json()
            assert post["fused"]["state"] == "calm"

            # 5. Complete intervention -> updates genuine preferences
            comp_resp = client.post(
                f"/v1/interventions/{intervention_id}/complete",
                headers=headers,
                json={"post_event_id": post["event_id"], "rating": 5},
            )
            assert comp_resp.status_code == 200
            comp = comp_resp.json()
            assert comp["reward"] > 0.0
            assert comp["helped"] is True
            assert comp["simulated"] is False

            prefs = db["preferences"].docs[0]
            assert prefs["step"] == 1
            assert prefs["bpm_pref"] is not None
            assert prefs["affinity"][str(chosen["style_cluster"])] > 0.5

            # 6. History & Insights
            hist_resp = client.get("/v1/history", headers=headers)
            assert hist_resp.status_code == 200
            assert len(hist_resp.json()["events"]) == 2

            bad_range = client.get(
                "/v1/history?from=2027-01-10T00:00:00Z&to=2027-01-01T00:00:00Z",
                headers=headers,
            )
            assert bad_range.status_code == 422
            assert bad_range.json()["error"]["code"] == "invalid_date_range"

            ins_resp = client.get("/v1/insights", headers=headers)
            assert ins_resp.status_code == 200
            ins = ins_resp.json()
            assert ins["total_events"] == 2
            assert ins["simulated_events_excluded"] == 0
            assert ins["state_distribution"]["stress"]["count"] == 1
            assert ins["state_distribution"]["calm"]["count"] == 1
            assert len(ins["top_clusters"]) == 1
            assert ins["top_clusters"][0]["style_cluster"] == chosen["style_cluster"]
            assert len(ins["interventions"]) == 1

            # 7. Research Export: 403 without research_use, 200 anonymized CSV with it
            exp_denied = client.get("/v1/export", headers=headers)
            assert exp_denied.status_code == 403
            assert exp_denied.json()["error"]["code"] == "consent_missing"

            client.put(
                "/v1/me/consents",
                headers=headers,
                json={
                    "camera": True,
                    "microphone": True,
                    "text": True,
                    "behavior": False,
                    "store_text": False,
                    "research_use": True,
                },
            )
            exp_ok = client.get("/v1/export", headers=headers)
            assert exp_ok.status_code == 200
            assert "text/csv" in exp_ok.headers["content-type"]
            csv_text = exp_ok.text
            assert user_id not in csv_text
            assert pre["event_id"] not in csv_text
            assert intervention_id not in csv_text
            assert "overwhelmed by deadlines" not in csv_text
            rows = list(csv.DictReader(io.StringIO(csv_text)))
            assert len(rows) == 2
            assert rows[0]["kind"] == "pre"
            assert rows[1]["kind"] == "post"


def test_simulated_events_and_interventions_do_not_contaminate_genuine_state() -> None:
    db = FakeDatabase()
    db["tracks"].docs.extend(generate_simulated_tracks(n=10, seed=5))

    app = create_app(db_override=db, allow_stub=True)
    with TestClient(app) as client:
        _, token = _start_user(client, text=True, research_use=True)
        headers = {"Authorization": f"Bearer {token}"}

        pre = client.post(
            "/v1/checkin",
            headers=headers,
            data={"kind": "pre", "text": "hello", "self_report": json.dumps({"valence": -0.6, "arousal": 0.6})},
        )
        assert pre.status_code == 200
        assert pre.json()["stub"] is True

        track_id = db["tracks"].docs[0]["track_id"]
        created = client.post(
            "/v1/interventions",
            headers=headers,
            json={"pre_event_id": pre.json()["event_id"], "track_id": track_id, "target": pre.json()["target"]},
        )
        int_id = created.json()["intervention_id"]

        post = client.post(
            "/v1/checkin",
            headers=headers,
            data={"kind": "post", "intervention_id": int_id, "text": "better"},
        )
        comp = client.post(
            f"/v1/interventions/{int_id}/complete",
            headers=headers,
            json={"post_event_id": post.json()["event_id"], "rating": 5},
        )
        assert comp.status_code == 200
        assert comp.json()["simulated"] is True

        # Genuine preferences untouched
        prefs = db["preferences"].docs[0]
        assert prefs["step"] == 0
        assert prefs["bpm_pref"] is None
        assert all(v == pytest.approx(0.5) for v in prefs["affinity"].values())

        # Genuine insights and research export exclude simulated records
        ins = client.get("/v1/insights", headers=headers).json()
        assert ins["total_events"] == 0
        assert ins["simulated_events_excluded"] == 2
        assert ins["simulated_interventions_excluded"] == 1
        assert ins["top_clusters"] == []
        assert ins["interventions"] == []

        exp = client.get("/v1/export", headers=headers)
        assert exp.status_code == 200
        rows = list(csv.DictReader(io.StringIO(exp.text)))
        assert rows == []


def test_crisis_detection_independent_of_models_and_excluded_from_stats() -> None:
    db = FakeDatabase()
    db["tracks"].docs.extend(_make_deam_catalog(5))

    # All models unavailable (allow_stub=False, no weights)
    registry = ModelRegistry(
        face=_MockModalityModel("face", lambda _: None, is_available=False, allow_stub=False),
        speech=_MockModalityModel("speech", lambda _: None, is_available=False, allow_stub=False),
        text=_MockModalityModel("text", lambda _: None, is_available=False, allow_stub=False),
        allow_stub=False,
    )
    app = create_app(db_override=db, models_override=registry)
    with TestClient(app) as client:
        _, token = _start_user(client, text=True, store_text=True, research_use=True)
        headers = {"Authorization": f"Bearer {token}"}
        client.put("/v1/me/settings", headers=headers, json={"region": "IN"})

        # Non-crisis request with all models unavailable -> 503 model_unavailable
        non_crisis = client.post("/v1/checkin", headers=headers, data={"text": "tired today"})
        assert non_crisis.status_code == 503
        assert non_crisis.json()["error"]["code"] == "model_unavailable"

        # Crisis language still triggers even with all models unavailable and store_text=True!
        crisis = client.post(
            "/v1/checkin",
            headers=headers,
            data={"text": "I want to kill myself", "self_report": json.dumps({"valence": -0.9, "arousal": 0.5})},
        )
        assert crisis.status_code == 200
        body = crisis.json()
        assert body["safety"] == {"flag": "crisis_language", "show_support": True}
        assert body["resources"] is not None
        assert len(body["resources"]["global_resources"]) >= 1
        assert len(body["resources"]["regional_resources"]) >= 1

        # Crisis text is NEVER stored even with store_text=True
        evt_doc = db["emotion_events"].docs[0]
        assert evt_doc["text_stored"] is None
        assert evt_doc["crisis_fallback"] is True

        # Recommendations and interventions blocked
        assert (
            client.get(f"/v1/recommendations?event_id={body['event_id']}", headers=headers).status_code
            == 403
        )
        assert (
            client.post(
                "/v1/interventions",
                headers=headers,
                json={"pre_event_id": body["event_id"], "track_id": "deam_0000", "target": {}},
            ).status_code
            == 403
        )

        # Crisis fallback excluded from insights & research export
        ins = client.get("/v1/insights", headers=headers).json()
        assert ins["total_events"] == 0
        assert ins["crisis_fallback_events_excluded"] == 1
        rows = list(csv.DictReader(io.StringIO(client.get("/v1/export", headers=headers).text)))
        assert rows == []


def test_crisis_post_checkin_blocks_reward_optimization() -> None:
    db = FakeDatabase()
    db["tracks"].docs.extend(_make_deam_catalog(5))
    registry = _make_registry()
    app = create_app(db_override=db, models_override=registry)
    with TestClient(app) as client:
        _, token = _start_user(client, text=True)
        headers = {"Authorization": f"Bearer {token}"}

        pre = client.post("/v1/checkin", headers=headers, data={"kind": "pre", "text": "stressed"})
        int_resp = client.post(
            "/v1/interventions",
            headers=headers,
            json={"pre_event_id": pre.json()["event_id"], "track_id": "deam_0000", "target": pre.json()["target"]},
        )
        int_id = int_resp.json()["intervention_id"]

        post = client.post(
            "/v1/checkin",
            headers=headers,
            data={"kind": "post", "intervention_id": int_id, "text": "I want to end my life"},
        )
        assert post.status_code == 200
        assert post.json()["safety"]["flag"] == "crisis_language"

        comp = client.post(
            f"/v1/interventions/{int_id}/complete",
            headers=headers,
            json={"post_event_id": post.json()["event_id"], "rating": 5},
        )
        assert comp.status_code == 403
        assert comp.json()["error"]["code"] == "safety_override"
        assert db["preferences"].docs[0]["step"] == 0


def test_degradation_malformed_outputs_low_confidence_and_concurrency() -> None:
    db = FakeDatabase()

    def _bad_face(_: Any) -> Any:
        raise RuntimeError("corrupt frame decoder error")

    def _malformed_speech(_: Any) -> Any:
        return {"probs": [float("nan")] * 8, "confidence": 0.9, "extra": {}}

    def _low_conf_text(_: Any) -> ModalityResult:
        return {"probs": _probs_for("happy", 0.45), "confidence": 0.45, "extra": {}}

    registry = _make_registry(
        face_fn=_bad_face,
        speech_fn=_malformed_speech,
        text_fn=_low_conf_text,
        max_concurrent=1,
    )
    app = create_app(db_override=db, models_override=registry)
    with TestClient(app) as client:
        _, token = _start_user(client, camera=True, microphone=True, text=True)
        headers = {"Authorization": f"Bearer {token}"}

        resp = client.post(
            "/v1/checkin",
            headers=headers,
            data={"text": "unsure how I feel"},
            files=[
                ("frames", ("f.jpg", b"abc", "image/jpeg")),
                ("audio", ("a.wav", b"def", "audio/wav")),
            ],
        )
        assert resp.status_code == 200
        body = resp.json()
        # Face errored and speech returned NaN -> degraded to text alone
        assert set(body["weights"].keys()) == {"text"}
        assert body["weights"]["text"] == pytest.approx(1.0)
        assert set(body["skipped"]) == {"face", "speech"}
        # Low confidence (0.45 <= 0.6) -> ambiguous with valid target
        assert body["fused"]["state"] == "ambiguous"
        assert body["fused"]["ambiguous"] is True
        assert body["target"]["mode"] in {"regulate", "maintain"}

    # Bounded concurrency check across 3 slow modalities with max_concurrent=1
    def _slow_ok(_: Any) -> ModalityResult:
        time.sleep(0.02)
        return {"probs": _probs_for("calm", 0.8), "confidence": 0.8, "extra": {}}

    slow_face = _MockModalityModel("face", _slow_ok)
    slow_speech = _MockModalityModel("speech", _slow_ok)
    slow_text = _MockModalityModel("text", _slow_ok)
    bounded_reg = ModelRegistry(
        face=slow_face,
        speech=slow_speech,
        text=slow_text,
        allow_stub=False,
        max_concurrent_inference=1,
    )
    app2 = create_app(db_override=FakeDatabase(), models_override=bounded_reg)
    with TestClient(app2) as c2:
        _, tok2 = _start_user(c2, camera=True, microphone=True, text=True)
        r = c2.post(
            "/v1/checkin",
            headers={"Authorization": f"Bearer {tok2}"},
            data={"text": "calm"},
            files=[
                ("frames", ("f.jpg", b"1", "image/jpeg")),
                ("audio", ("a.wav", b"2", "audio/wav")),
            ],
        )
        assert r.status_code == 200
        assert slow_face.max_seen_concurrency <= 1
        assert slow_speech.max_seen_concurrency <= 1
        assert slow_text.max_seen_concurrency <= 1


def test_persistent_negative_and_per_user_gate_calibration() -> None:
    db = FakeDatabase()
    # Low confidence (0.58 <= 0.6) initially produces 'ambiguous'
    registry = _make_registry(
        text_fn=lambda _: {
            "probs": _probs_for("sad", 0.58),
            "confidence": 0.58,
            "extra": {},
        }
    )
    app = create_app(db_override=db, models_override=registry)
    with TestClient(app) as client:
        user_id, token = _start_user(client, camera=False, microphone=False, text=True)
        headers = {"Authorization": f"Bearer {token}"}

        # 7 negative check-ins with self_report -> no persistent_negative yet, no gate change yet
        for _ in range(7):
            r = client.post(
                "/v1/checkin",
                headers=headers,
                data={
                    "text": "rough day",
                    "self_report": json.dumps({"valence": -0.6, "arousal": -0.3}),
                },
            )
            assert r.status_code == 200
            assert r.json()["safety"]["flag"] is None

        # 8th negative check-in triggers persistent_negative
        r8 = client.post(
            "/v1/checkin",
            headers=headers,
            data={
                "text": "still rough",
                "self_report": json.dumps({"valence": -0.6, "arousal": -0.3}),
            },
        )
        assert r8.status_code == 200
        assert r8.json()["safety"] == {"flag": "persistent_negative", "show_support": True}
        assert r8.json()["resources"] is not None

        # 9th check-in within 3-day cooldown -> persistent_negative suppressed; gate still 0.6
        r9 = client.post(
            "/v1/checkin",
            headers=headers,
            data={
                "text": "still down",
                "self_report": json.dumps({"valence": -0.6, "arousal": -0.3}),
            },
        )
        assert r9.json()["safety"]["flag"] is None
        assert db["users"].docs[0]["gate"] == pytest.approx(0.6)

        # 10th self-reported check-in: >50% ambiguous -> gate lowers by 0.05 to 0.55
        r10 = client.post(
            "/v1/checkin",
            headers=headers,
            data={
                "text": "same",
                "self_report": json.dumps({"valence": -0.6, "arousal": -0.3}),
            },
        )
        assert r10.status_code == 200
        assert db["users"].docs[0]["gate"] == pytest.approx(0.55)

        # Check-in WITHOUT self_report (unchanged evidence) must NOT keep lowering gate
        client.post("/v1/checkin", headers=headers, data={"text": "no self report"})
        assert db["users"].docs[0]["gate"] == pytest.approx(0.55)

        # Manual override blocks auto-calibration; clearing override restores default
        client.put("/v1/me/settings", headers=headers, json={"gate_override": 0.68})
        assert db["users"].docs[0]["gate"] == pytest.approx(0.68)
        client.post(
            "/v1/checkin",
            headers=headers,
            data={
                "text": "with self report",
                "self_report": json.dumps({"valence": -0.6, "arousal": -0.3}),
            },
        )
        assert db["users"].docs[0]["gate"] == pytest.approx(0.68)

        clear_resp = client.put("/v1/me/settings", headers=headers, json={"gate_override": None})
        assert clear_resp.status_code == 200
        assert clear_resp.json()["gate"] == pytest.approx(0.6)


def test_intervention_validation_and_cross_user_isolation() -> None:
    db = FakeDatabase()
    db["tracks"].docs.extend(_make_deam_catalog(5))
    registry = _make_registry()
    app = create_app(db_override=db, models_override=registry)
    with TestClient(app) as client:
        _, tok_a = _start_user(client, text=True)
        _, tok_b = _start_user(client, text=True)
        hdr_a = {"Authorization": f"Bearer {tok_a}"}
        hdr_b = {"Authorization": f"Bearer {tok_b}"}

        pre = client.post("/v1/checkin", headers=hdr_a, data={"kind": "pre", "text": "stressed"}).json()
        standalone = client.post("/v1/checkin", headers=hdr_a, data={"kind": "standalone", "text": "hi"}).json()
        int_id = client.post(
            "/v1/interventions",
            headers=hdr_a,
            json={"pre_event_id": pre["event_id"], "track_id": "deam_0000", "target": pre["target"]},
        ).json()["intervention_id"]

        # User B cannot submit post check-in for User A's intervention
        assert (
            client.post(
                "/v1/checkin",
                headers=hdr_b,
                data={"kind": "post", "intervention_id": int_id, "text": "hijack"},
            ).status_code
            == 404
        )
        # User B cannot see User A's history or insights
        assert client.get("/v1/history", headers=hdr_b).json()["events"] == []
        assert client.get("/v1/insights", headers=hdr_b).json()["total_events"] == 0

        # Cannot reuse pre_event_id as post_event_id
        assert (
            client.post(
                f"/v1/interventions/{int_id}/complete",
                headers=hdr_a,
                json={"post_event_id": pre["event_id"], "rating": 4},
            ).status_code
            == 422
        )
        # Cannot attach standalone event as post_event_id
        assert (
            client.post(
                f"/v1/interventions/{int_id}/complete",
                headers=hdr_a,
                json={"post_event_id": standalone["event_id"], "rating": 4},
            ).status_code
            == 422
        )

        # Backdated post timestamp rejected
        post = client.post(
            "/v1/checkin",
            headers=hdr_a,
            data={"kind": "post", "intervention_id": int_id, "text": "calm"},
        ).json()
        for doc in db["emotion_events"].docs:
            if doc["event_id"] == post["event_id"]:
                doc["ts"] = datetime.now(UTC) - timedelta(days=1)
        assert (
            client.post(
                f"/v1/interventions/{int_id}/complete",
                headers=hdr_a,
                json={"post_event_id": post["event_id"], "rating": 4},
            ).status_code
            == 422
        )

        # Restore valid timestamp and complete once
        for doc in db["emotion_events"].docs:
            if doc["event_id"] == post["event_id"]:
                doc["ts"] = datetime.now(UTC) + timedelta(seconds=1)
        assert (
            client.post(
                f"/v1/interventions/{int_id}/complete",
                headers=hdr_a,
                json={"post_event_id": post["event_id"], "rating": 4},
            ).status_code
            == 200
        )

        # Cannot reuse post_event_id on a second intervention
        int2 = client.post(
            "/v1/interventions",
            headers=hdr_a,
            json={"pre_event_id": standalone["event_id"], "track_id": "deam_0001", "target": standalone["target"]},
        ).json()["intervention_id"]
        # Force post_event's intervention_id to match int2 or verify reuse guard triggers
        for doc in db["emotion_events"].docs:
            if doc["event_id"] == post["event_id"]:
                doc["intervention_id"] = int2
        reuse_resp = client.post(
            f"/v1/interventions/{int2}/complete",
            headers=hdr_a,
            json={"post_event_id": post["event_id"], "rating": 4},
        )
        assert reuse_resp.status_code == 409
        assert reuse_resp.json()["error"]["code"] == "event_already_used"


@pytest.mark.asyncio
async def test_chunked_oversized_malformed_multipart_and_zero_disk_spooling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = FakeDatabase()
    registry = _make_registry()
    app = create_app(db_override=db, models_override=registry)

    # Spy on SpooledTemporaryFile to prove multipart never spools raw media to disk
    spool_calls: list[Any] = []
    orig_spool = tempfile.SpooledTemporaryFile

    def _spy_spool(*args: Any, **kwargs: Any) -> Any:
        spool_calls.append((args, kwargs))
        return orig_spool(*args, **kwargs)

    monkeypatch.setattr(tempfile, "SpooledTemporaryFile", _spy_spool)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        auth = await ac.post(
            "/v1/auth/start",
            json={"age_confirmed_18_plus": True, "consents": {"camera": True, "microphone": True, "text": True}},
        )
        headers = {"Authorization": f"Bearer {auth.json()['token']}"}

        # 1. Chunked request without Content-Length exceeding 2 MB -> 413
        boundary = "----auraboundary"

        async def _oversized_chunk_stream() -> AsyncIterator[bytes]:
            yield (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="frames"; filename="f.jpg"\r\n'
                f"Content-Type: image/jpeg\r\n\r\n"
            ).encode()
            chunk = b"J" * (512 * 1024)
            for _ in range(5):  # > 2.5 MB total, streamed without Content-Length
                yield chunk
            yield f"\r\n--{boundary}--\r\n".encode()

        chunk_resp = await ac.post(
            "/v1/checkin",
            headers={**headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
            content=_oversized_chunk_stream(),
        )
        assert chunk_resp.status_code == 413
        assert chunk_resp.json()["error"]["code"] == "payload_too_large"

        # 2. Oversized individual audio part (> 200 KB) inside valid multipart -> 413
        big_audio = b"A" * (200 * 1024 + 10)
        mp_big_audio = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="audio"; filename="big.wav"\r\n'
            f"Content-Type: audio/wav\r\n\r\n"
        ).encode() + big_audio + f"\r\n--{boundary}--\r\n".encode()

        audio_resp = await ac.post(
            "/v1/checkin",
            headers={**headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
            content=mp_big_audio,
        )
        assert audio_resp.status_code == 413
        assert audio_resp.json()["error"]["code"] == "payload_too_large"

        # 3. Malformed multipart (missing boundary / truncated) -> 422
        missing_boundary = await ac.post(
            "/v1/checkin",
            headers={**headers, "Content-Type": "multipart/form-data"},
            content=b"garbage",
        )
        assert missing_boundary.status_code == 422
        assert missing_boundary.json()["error"]["code"] == "validation_error"

        # 4. Unexpected field in multipart -> 422
        unexpected_field = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="extra_field"\r\n\r\n'
            f"val\r\n--{boundary}--\r\n"
        ).encode()
        unexp_resp = await ac.post(
            "/v1/checkin",
            headers={**headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
            content=unexpected_field,
        )
        assert unexp_resp.status_code == 422

        # 5. Valid multipart succeeds and never touched SpooledTemporaryFile
        valid_mp = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="frames"; filename="f.jpg"\r\n'
            f"Content-Type: image/jpeg\r\n\r\n"
        ).encode() + (b"J" * 1024) + f"\r\n--{boundary}--\r\n".encode()
        ok_resp = await ac.post(
            "/v1/checkin",
            headers={**headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
            content=valid_mp,
        )
        assert ok_resp.status_code == 200
        assert spool_calls == []

    # 6. Direct ASGI streaming middleware check without Content-Length (> 2 MB chunked)
    from app.api.multipart_guard import CheckinBodySizeMiddleware

    async def _echo_app(scope: Any, receive: Any, send: Any) -> None:
        while True:
            msg = await receive()
            if msg["type"] == "http.request" and not msg.get("more_body", False):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    guarded = CheckinBodySizeMiddleware(_echo_app, max_bytes=2 * 1024 * 1024)
    chunks = [
        {"type": "http.request", "body": b"z" * (512 * 1024), "more_body": True}
        for _ in range(5)
    ]
    chunk_iter = iter(chunks)
    sent: list[dict[str, Any]] = []

    async def _fake_receive() -> dict[str, Any]:
        return next(chunk_iter, {"type": "http.request", "body": b"", "more_body": False})

    async def _fake_send(msg: dict[str, Any]) -> None:
        sent.append(msg)

    await guarded(
        {"type": "http", "method": "POST", "path": "/v1/checkin", "headers": []},
        _fake_receive,
        _fake_send,
    )
    assert sent[0]["status"] == 413
    assert json.loads(sent[1]["body"])["error"]["code"] == "payload_too_large"
