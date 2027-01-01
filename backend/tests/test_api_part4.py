"""Part 4 API tests using FakeDatabase and 200 SIMULATED tracks."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.fake_db import FakeDatabase

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from seed_tracks import generate_simulated_tracks  # noqa: E402


@pytest.fixture()
def fake_db() -> FakeDatabase:
    db = FakeDatabase()
    db["tracks"].docs.extend(generate_simulated_tracks(n=200, seed=42))
    return db


@pytest.fixture()
def client(fake_db: FakeDatabase, tmp_path: Path) -> TestClient:
    # Explicit allow_stub=True for Part 4 simulated-catalog API tests
    app = create_app(db_override=fake_db, allow_stub=True)
    app.state.music_dir = tmp_path
    with TestClient(app) as test_client:
        yield test_client


def _start_user(client: TestClient) -> tuple[str, str]:
    resp = client.post(
        "/v1/auth/start",
        json={
            "age_confirmed_18_plus": True,
            "consents": {
                "camera": False,
                "microphone": False,
                "text": True,
                "behavior": False,
                "store_text": False,
                "research_use": False,
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    return data["user_id"], data["token"]


def test_full_recommendation_and_completion_updates_preferences(
    client: TestClient,
    fake_db: FakeDatabase,
) -> None:
    user_id, token = _start_user(client)
    headers = {"Authorization": f"Bearer {token}"}

    # Pre check-in
    pre_resp = client.post(
        "/v1/checkin",
        headers=headers,
        data={"text": "feeling stressed", "kind": "pre"},
    )
    assert pre_resp.status_code == 200
    pre_event_id = pre_resp.json()["event_id"]

    # Adjust pre event V-A in fake DB to simulate Stress -> Calm shift
    for doc in fake_db["emotion_events"].docs:
        if doc["event_id"] == pre_event_id:
            doc["fused"] = {"valence": -0.4, "arousal": 0.5, "state": "stress", "state_confidence": 0.8}

    # Get recommendations
    rec_resp = client.get(
        f"/v1/recommendations?event_id={pre_event_id}&n=5",
        headers=headers,
    )
    assert rec_resp.status_code == 200
    tracks = rec_resp.json()["tracks"]
    assert len(tracks) == 5
    chosen = tracks[0]

    # Start intervention
    int_resp = client.post(
        "/v1/interventions",
        headers=headers,
        json={
            "pre_event_id": pre_event_id,
            "track_id": chosen["track_id"],
            "target": {"mode": "regulate", "state": "calm", "valence": 0.05, "arousal": 0.25},
        },
    )
    assert int_resp.status_code == 200
    intervention_id = int_resp.json()["intervention_id"]

    # Post check-in
    post_resp = client.post(
        "/v1/checkin",
        headers=headers,
        data={"text": "much calmer", "kind": "post", "intervention_id": intervention_id},
    )
    assert post_resp.status_code == 200
    post_event_id = post_resp.json()["event_id"]
    for doc in fake_db["emotion_events"].docs:
        if doc["event_id"] == post_event_id:
            doc["fused"] = {"valence": 0.0, "arousal": 0.2, "state": "calm", "state_confidence": 0.8}

    # Complete intervention
    comp_resp = client.post(
        f"/v1/interventions/{intervention_id}/complete",
        headers=headers,
        json={"post_event_id": post_event_id, "rating": 5},
    )
    assert comp_resp.status_code == 200
    comp = comp_resp.json()
    assert comp["reward"] > 0.0
    assert comp["helped"] is True
    assert comp["delta"]["arousal"] == pytest.approx(-0.3, abs=1e-6)
    assert comp["effective"]["arousal"] > 0.0

    # Simulated catalog/stub updates go to the isolated 'simulated' bucket,
    # keeping genuine preferences uncontaminated (step == 0).
    prefs = fake_db["preferences"].docs[0]
    assert prefs["user_id"] == user_id
    assert prefs["step"] == 0
    assert prefs["simulated"]["step"] == 1
    assert prefs["simulated"]["bpm_pref"] is not None

    # Duplicate completion rejected with 409 and does not increment step
    dup_resp = client.post(
        f"/v1/interventions/{intervention_id}/complete",
        headers=headers,
        json={"post_event_id": post_event_id, "rating": 5},
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "intervention_already_completed"
    assert fake_db["preferences"].docs[0]["simulated"]["step"] == 1


@pytest.mark.asyncio
async def test_concurrent_intervention_completion_runs_once(
    fake_db: FakeDatabase,
) -> None:
    app = create_app(db_override=fake_db, allow_stub=True)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        auth = await ac.post(
            "/v1/auth/start",
            json={
                "age_confirmed_18_plus": True,
                "consents": {"text": True},
            },
        )
        token = auth.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        pre = await ac.post("/v1/checkin", headers=headers, data={"text": "a", "kind": "pre"})
        pre_id = pre.json()["event_id"]
        track_id = fake_db["tracks"].docs[0]["track_id"]

        created = await ac.post(
            "/v1/interventions",
            headers=headers,
            json={
                "pre_event_id": pre_id,
                "track_id": track_id,
                "target": {"mode": "regulate", "state": "calm", "valence": 0.0, "arousal": 0.0},
            },
        )
        int_id = created.json()["intervention_id"]
        post = await ac.post(
            "/v1/checkin",
            headers=headers,
            data={"text": "b", "kind": "post", "intervention_id": int_id},
        )
        post_id = post.json()["event_id"]

        r1, r2 = await asyncio.gather(
            ac.post(
                f"/v1/interventions/{int_id}/complete",
                headers=headers,
                json={"post_event_id": post_id, "rating": 4},
            ),
            ac.post(
                f"/v1/interventions/{int_id}/complete",
                headers=headers,
                json={"post_event_id": post_id, "rating": 4},
            ),
        )
        statuses = sorted([r1.status_code, r2.status_code])
        assert statuses == [200, 409]
        assert fake_db["preferences"].docs[0]["step"] == 0
        assert fake_db["preferences"].docs[0]["simulated"]["step"] == 1


def test_cross_user_isolation_and_safety_override(
    client: TestClient,
    fake_db: FakeDatabase,
) -> None:
    _, token_a = _start_user(client)
    _, token_b = _start_user(client)
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    pre_a = client.post("/v1/checkin", headers=headers_a, data={"text": "ok", "kind": "pre"})
    event_a = pre_a.json()["event_id"]

    # User B cannot access User A's event
    assert (
        client.get(f"/v1/recommendations?event_id={event_a}", headers=headers_b).status_code
        == 404
    )
    track_id = fake_db["tracks"].docs[0]["track_id"]
    assert (
        client.post(
            "/v1/interventions",
            headers=headers_b,
            json={"pre_event_id": event_a, "track_id": track_id, "target": {}},
        ).status_code
        == 404
    )

    # Server-side crisis_language flag blocks recommendations and interventions
    for doc in fake_db["emotion_events"].docs:
        if doc["event_id"] == event_a:
            doc["safety_flag"] = "crisis_language"

    rec_blocked = client.get(f"/v1/recommendations?event_id={event_a}", headers=headers_a)
    assert rec_blocked.status_code == 403
    assert rec_blocked.json()["error"]["code"] == "safety_override"

    int_blocked = client.post(
        "/v1/interventions",
        headers=headers_a,
        json={"pre_event_id": event_a, "track_id": track_id, "target": {}},
    )
    assert int_blocked.status_code == 403
    assert int_blocked.json()["error"]["code"] == "safety_override"


def test_audio_endpoint_blocks_simulated_and_path_traversal(
    client: TestClient,
    fake_db: FakeDatabase,
    tmp_path: Path,
) -> None:
    # Simulated track -> 404
    sim_resp = client.get("/v1/tracks/sim_0000/audio")
    assert sim_resp.status_code == 404
    assert sim_resp.json()["error"]["code"] == "audio_not_available"

    # Path traversal track -> 403
    fake_db["tracks"].docs.append(
        {
            "track_id": "evil_track",
            "title": "Evil",
            "path": "../../etc/passwd",
            "source": "DEAM",
        }
    )
    evil_resp = client.get("/v1/tracks/evil_track/audio")
    assert evil_resp.status_code == 403
    assert evil_resp.json()["error"]["code"] == "invalid_audio_path"

    # Authorized file inside music_dir -> 200
    audio_file = tmp_path / "sample.mp3"
    audio_file.write_bytes(b"ID3-fake-mp3")
    fake_db["tracks"].docs.append(
        {
            "track_id": "deam_ok",
            "title": "Valid",
            "path": "sample.mp3",
            "source": "DEAM",
        }
    )
    ok_resp = client.get("/v1/tracks/deam_ok/audio")
    assert ok_resp.status_code == 200
    assert ok_resp.content == b"ID3-fake-mp3"
