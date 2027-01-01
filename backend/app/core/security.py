"""JWT authentication, environment settings, and pseudonymous ID generation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import uuid4

import jwt
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.errors import AppError


class EnvSettings(BaseSettings):
    """Runtime settings loaded from environment / .env (no secrets committed)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    aura_env: str = "development"
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "aura"
    jwt_secret: str = "dev-insecure-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 10080
    aura_allow_stub_inference: bool = False
    aura_face_weights: str | None = None
    aura_speech_weights: str | None = None
    aura_text_weights_dir: str | None = None
    aura_calibration_path: str | None = None


@lru_cache(maxsize=1)
def get_env_settings() -> EnvSettings:
    """Return cached environment settings."""
    return EnvSettings()


def generate_id(prefix: str) -> str:
    """Generate a pseudonymous prefixed identifier."""
    return f"{prefix}_{uuid4().hex[:16]}"


def create_access_token(
    user_id: str,
    settings: EnvSettings | None = None,
) -> str:
    """Create a signed JWT for the given pseudonymous user_id."""
    cfg = settings or get_env_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "iat": now,
        "exp": now + timedelta(minutes=cfg.jwt_expire_minutes),
    }
    return jwt.encode(payload, cfg.jwt_secret, algorithm=cfg.jwt_algorithm)


def decode_access_token(
    token: str,
    settings: EnvSettings | None = None,
) -> str:
    """Decode and validate a JWT, returning its subject user_id."""
    cfg = settings or get_env_settings()
    try:
        payload = jwt.decode(
            token,
            cfg.jwt_secret,
            algorithms=[cfg.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise AppError(
            status_code=401,
            code="unauthorized",
            message="Invalid or expired authentication token",
        ) from exc

    user_id = payload.get("sub")
    if not isinstance(user_id, str) or not user_id:
        raise AppError(
            status_code=401,
            code="unauthorized",
            message="Authentication token missing subject",
        )
    return user_id
