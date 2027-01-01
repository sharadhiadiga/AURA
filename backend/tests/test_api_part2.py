"""Part 2 API tests using the in-memory FakeDatabase (mocked DB, not live MongoDB)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.security import get_env_settings
from app.db.repositories import USER_SCOPED_COLLECTIONS
from app.main import create_app
from tests.fake_db import FakeDatabase


@pytest.fixture()
def fake_db() -> FakeDatabase:
    return FakeDatabase()


@pytest.fixture()
def client(fake_db: FakeDatabase) -> TestClient:
    # Explicit allow_stub=True for Part 2 API contract tests without trained weights
    app = create_app(db_override=fake_db, allow_stub=True)
    with TestClient(app) as test_client:
        yield test_client


def _start_user(
    client: TestClient,
    *,
    camera: bool = False,
    microphone: bool = False,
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


def test_age_confirmation_required(client: TestClient) -> None:
    resp = client.post(
        "/v1/auth/start",
        json={
            "age_confirmed_18_plus": False,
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
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "age_confirmation_required"


def test_401_without_token(client: TestClient) -> None:
    resp = client.put(
        "/v1/me/consents",
        json={
            "camera": True,
            "microphone": False,
            "text": True,
            "behavior": False,
            "store_text": False,
            "research_use": False,
        },
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"

    del_resp = client.delete("/v1/me")
    assert del_resp.status_code == 401

    chk_resp = client.post("/v1/checkin", data={"text": "hello"})
    assert chk_resp.status_code == 401


def test_403_consent_missing(client: TestClient) -> None:
    _, token = _start_user(client, camera=False, microphone=False, text=False)
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/v1/checkin",
        headers=headers,
        data={"text": "I feel stressed today"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "consent_missing"


def test_422_no_modalities(client: TestClient) -> None:
    _, token = _start_user(client, camera=True, microphone=True, text=True)
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/v1/checkin",
        headers=headers,
        data={"kind": "standalone"},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "no_modalities"


def test_413_payload_too_large(client: TestClient) -> None:
    _, token = _start_user(client, camera=True, microphone=True, text=True)
    headers = {"Authorization": f"Bearer {token}"}

    # Text exceeding 2000 chars
    resp_text = client.post(
        "/v1/checkin",
        headers=headers,
        data={"text": "a" * 2001},
    )
    assert resp_text.status_code == 413
    assert resp_text.json()["error"]["code"] == "payload_too_large"

    # Frame exceeding 200 KB
    oversized_frame = b"x" * (200 * 1024 + 1)
    resp_frame = client.post(
        "/v1/checkin",
        headers=headers,
        files=[("frames", ("frame.jpg", oversized_frame, "image/jpeg"))],
    )
    assert resp_frame.status_code == 413
    assert resp_frame.json()["error"]["code"] == "payload_too_large"


def test_checkin_stub_response_and_no_raw_media_stored(
    client: TestClient,
    fake_db: FakeDatabase,
) -> None:
    user_id, token = _start_user(
        client,
        camera=True,
        microphone=False,
        text=True,
        store_text=False,
    )
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/v1/checkin",
        headers=headers,
        data={"text": "feeling calm", "kind": "standalone"},
        files=[
            ("frames", ("frame1.jpg", b"fake-jpeg-bytes", "image/jpeg")),
            ("audio", ("audio.wav", b"fake-wav-bytes", "audio/wav")),
        ],
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["stub"] is True
    assert body["event_id"].startswith("evt_")
    assert body["modalities"]["face"] is not None
    assert body["modalities"]["text"] is not None
    assert body["modalities"]["speech"] is None
    assert "speech" in body["skipped"]
    assert set(body["weights"].keys()) == {"face", "text"}
    assert body["safety"] == {"flag": None, "show_support": False}

    # Verify stored event has no raw media and text_stored is None (store_text=False)
    stored_events = fake_db["emotion_events"].docs
    assert len(stored_events) == 1
    evt = stored_events[0]
    assert evt["user_id"] == user_id
    assert evt["text_stored"] is None
    assert "frames" not in evt
    assert "audio" not in evt


def test_consent_revocation_and_settings_update(client: TestClient) -> None:
    _, token = _start_user(client, camera=False, microphone=False, text=True)
    headers = {"Authorization": f"Bearer {token}"}

    # Revoke text consent
    put_resp = client.put(
        "/v1/me/consents",
        headers=headers,
        json={
            "camera": False,
            "microphone": False,
            "text": False,
            "behavior": False,
            "store_text": False,
            "research_use": False,
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["text"] is False

    # Immediate enforcement on next check-in
    chk_resp = client.post("/v1/checkin", headers=headers, data={"text": "hello"})
    assert chk_resp.status_code == 403
    assert chk_resp.json()["error"]["code"] == "consent_missing"

    # Settings update
    set_resp = client.put(
        "/v1/me/settings",
        headers=headers,
        json={"region": "IN", "gate_override": 0.55},
    )
    assert set_resp.status_code == 200
    assert set_resp.json() == {"region": "IN", "gate": 0.55}


def test_delete_me_removes_all_user_documents(
    client: TestClient,
    fake_db: FakeDatabase,
) -> None:
    user_id, token = _start_user(client, camera=False, microphone=False, text=True)
    headers = {"Authorization": f"Bearer {token}"}

    # Create session and emotion event
    chk_resp = client.post("/v1/checkin", headers=headers, data={"text": "check in"})
    assert chk_resp.status_code == 200

    # Also seed an intervention doc to verify every user-scoped collection is cleared
    fake_db["interventions"].docs.append(
        {"intervention_id": "int_test", "user_id": user_id}
    )

    del_resp = client.delete("/v1/me", headers=headers)
    assert del_resp.status_code == 204

    for col_name in USER_SCOPED_COLLECTIONS:
        remaining = [
            doc for doc in fake_db[col_name].docs if doc.get("user_id") == user_id
        ]
        assert remaining == [], f"Documents still exist in {col_name}"

    # Subsequent request with old token must be rejected with 401
    after_resp = client.delete("/v1/me", headers=headers)
    assert after_resp.status_code == 401


def test_expired_and_invalid_jwt_rejected(client: TestClient) -> None:
    user_id, _ = _start_user(client)
    settings = get_env_settings()

    # Expired token
    expired_token = jwt.encode(
        {
            "sub": user_id,
            "iat": datetime.now(UTC) - timedelta(hours=2),
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    exp_resp = client.delete(
        "/v1/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert exp_resp.status_code == 401
    assert exp_resp.json()["error"]["code"] == "unauthorized"

    # Wrong signature
    wrong_sig = jwt.encode(
        {"sub": user_id, "exp": datetime.now(UTC) + timedelta(hours=1)},
        "wrong-secret-key",
        algorithm=settings.jwt_algorithm,
    )
    sig_resp = client.delete(
        "/v1/me",
        headers={"Authorization": f"Bearer {wrong_sig}"},
    )
    assert sig_resp.status_code == 401
    assert sig_resp.json()["error"]["code"] == "unauthorized"

    # Malformed token
    bad_resp = client.delete(
        "/v1/me",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert bad_resp.status_code == 401
    assert bad_resp.json()["error"]["code"] == "unauthorized"


def test_cross_user_data_isolation(
    client: TestClient,
    fake_db: FakeDatabase,
) -> None:
    user_a, token_a = _start_user(client, text=True)
    user_b, token_b = _start_user(client, text=True)
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Both users check in
    assert client.post("/v1/checkin", headers=headers_a, data={"text": "a"}).status_code == 200
    assert client.post("/v1/checkin", headers=headers_b, data={"text": "b"}).status_code == 200

    # User A updates settings & deletes their account
    assert (
        client.put("/v1/me/settings", headers=headers_a, json={"region": "IN"}).status_code
        == 200
    )
    assert client.delete("/v1/me", headers=headers_a).status_code == 204

    # User B's data and token remain completely intact
    chk_b = client.post("/v1/checkin", headers=headers_b, data={"text": "still here"})
    assert chk_b.status_code == 200
    assert len([d for d in fake_db["users"].docs if d["user_id"] == user_b]) == 1
    assert len([d for d in fake_db["emotion_events"].docs if d["user_id"] == user_b]) == 2
    assert len([d for d in fake_db["users"].docs if d["user_id"] == user_a]) == 0


def test_oversized_content_length_rejected_before_spooling(client: TestClient) -> None:
    _, token = _start_user(client, camera=True, text=True)
    resp = client.post(
        "/v1/checkin",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Length": str(3 * 1024 * 1024),
        },
        data={"text": "hello"},
    )
    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "payload_too_large"
