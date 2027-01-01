"""Common API response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """Structured error body per TRD §13."""

    code: str
    message: str


class ErrorResponse(BaseModel):
    """Top-level error wrapper."""

    error: ErrorDetail
