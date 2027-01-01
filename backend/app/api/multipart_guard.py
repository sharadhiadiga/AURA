"""Streaming ASGI body-size limiter and zero-disk in-memory multipart parser."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs

from python_multipart import MultipartParser
from python_multipart.exceptions import MultipartParseError, ParseError
from python_multipart.multipart import parse_options_header
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import LimitsConfig, get_config
from app.core.errors import AppError

ALLOWED_MULTIPART_FIELDS = frozenset(
    {
        "session_id",
        "kind",
        "intervention_id",
        "frames",
        "audio",
        "text",
        "behavior",
        "self_report",
    }
)


class _StreamingPayloadTooLargeError(Exception):
    """Internal signal raised when streamed request bytes exceed ceiling."""


class CheckinBodySizeMiddleware:
    """Pure ASGI middleware bounding POST /v1/checkin with or without Content-Length."""

    def __init__(self, app: ASGIApp, max_bytes: int | None = None) -> None:
        self.app = app
        self._max_bytes_override = max_bytes

    def _max_bytes(self) -> int:
        if self._max_bytes_override is not None:
            return self._max_bytes_override
        return get_config().limits.max_checkin_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") != "POST" or scope.get("path") != "/v1/checkin":
            await self.app(scope, receive, send)
            return

        max_bytes = self._max_bytes()
        for name, value in scope.get("headers", []):
            if name.lower() == b"content-length":
                try:
                    content_length = int(value.decode("ascii"))
                except (UnicodeDecodeError, ValueError):
                    resp = JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "payload_too_large",
                                "message": "Invalid Content-Length header on check-in request",
                            }
                        },
                    )
                    await resp(scope, receive, send)
                    return
                if content_length < 0 or content_length > max_bytes:
                    resp = JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "payload_too_large",
                                "message": f"Check-in request body exceeds {max_bytes} byte limit",
                            }
                        },
                    )
                    await resp(scope, receive, send)
                    return

        received_bytes = 0
        response_started = False

        async def guarded_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                received_bytes += len(chunk)
                if received_bytes > max_bytes:
                    raise _StreamingPayloadTooLargeError()
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, guarded_receive, tracked_send)
        except _StreamingPayloadTooLargeError:
            if not response_started:
                resp = JSONResponse(
                    status_code=413,
                    content={
                        "error": {
                            "code": "payload_too_large",
                            "message": f"Check-in request body exceeds {max_bytes} byte limit",
                        }
                    },
                )
                await resp(scope, receive, send)


@dataclass
class ParsedCheckinPayload:
    """In-memory check-in inputs (zero disk spooling; clearable after inference)."""

    session_id: str | None = None
    kind: str = "standalone"
    intervention_id: str | None = None
    frames: list[bytes] = field(default_factory=list)
    audio: bytes | None = None
    text: str | None = None
    behavior: str | None = None
    self_report: str | None = None

    def clear(self) -> None:
        """Drop references to raw media buffers immediately after processing."""
        self.frames.clear()
        self.audio = None


def _decode_utf8(raw: bytes | bytearray, field_name: str) -> str:
    try:
        return bytes(raw).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AppError(
            status_code=422,
            code="validation_error",
            message=f"Field '{field_name}' must be valid UTF-8",
        ) from exc


class _InMemoryMultipartCollector:
    """Multipart callbacks enforcing per-part byte limits before full buffering."""

    def __init__(self, charset: str, limits: LimitsConfig) -> None:
        self.charset = charset
        self.limits = limits
        self.frames: list[bytes] = []
        self.audio: bytes | None = None
        self.audio_seen = False
        self.fields: dict[str, str] = {}

        self._header_name = bytearray()
        self._header_value = bytearray()
        self._headers: dict[bytes, bytes] = {}
        self._header_bytes = 0

        self._part_name: str = ""
        self._is_file: bool = False
        self._part_buf = bytearray()
        self._part_limit: int = limits.max_field_bytes
        self._part_count = 0
        self._max_parts = limits.max_frames + 12

    def clear_buffers(self) -> None:
        self._header_name.clear()
        self._header_value.clear()
        self._headers.clear()
        self._part_buf.clear()
        self.frames.clear()
        self.audio = None

    def on_part_begin(self) -> None:
        self._part_count += 1
        if self._part_count > self._max_parts:
            raise AppError(
                status_code=413,
                code="payload_too_large",
                message="Too many multipart sections in check-in request",
            )
        self._header_name.clear()
        self._header_value.clear()
        self._headers.clear()
        self._header_bytes = 0
        self._part_name = ""
        self._is_file = False
        self._part_buf = bytearray()
        self._part_limit = self.limits.max_field_bytes

    def on_header_field(self, data: bytes, start: int, end: int) -> None:
        self._header_bytes += end - start
        if self._header_bytes > self.limits.max_field_bytes:
            raise AppError(
                status_code=413,
                code="payload_too_large",
                message="Multipart part headers exceed size limit",
            )
        self._header_name.extend(data[start:end])

    def on_header_value(self, data: bytes, start: int, end: int) -> None:
        self._header_bytes += end - start
        if self._header_bytes > self.limits.max_field_bytes:
            raise AppError(
                status_code=413,
                code="payload_too_large",
                message="Multipart part headers exceed size limit",
            )
        self._header_value.extend(data[start:end])

    def on_header_end(self) -> None:
        key = bytes(self._header_name).lower()
        val = bytes(self._header_value)
        self._headers[key] = val
        self._header_name.clear()
        self._header_value.clear()

    def on_headers_finished(self) -> None:
        disp = self._headers.get(b"content-disposition")
        if not disp:
            raise AppError(
                status_code=422,
                code="validation_error",
                message="Multipart part missing Content-Disposition header",
            )
        _, options = parse_options_header(disp)
        raw_name = options.get(b"name")
        if not raw_name:
            raise AppError(
                status_code=422,
                code="validation_error",
                message="Multipart part missing field name",
            )
        try:
            field_name = raw_name.decode(self.charset)
        except UnicodeDecodeError as exc:
            raise AppError(
                status_code=422,
                code="validation_error",
                message="Invalid field name encoding",
            ) from exc

        if field_name not in ALLOWED_MULTIPART_FIELDS:
            raise AppError(
                status_code=422,
                code="validation_error",
                message=f"Unexpected check-in field '{field_name}'",
            )

        self._part_name = field_name
        self._is_file = b"filename" in options or field_name in {"frames", "audio"}

        if field_name == "frames":
            if len(self.frames) >= self.limits.max_frames:
                raise AppError(
                    status_code=413,
                    code="payload_too_large",
                    message=f"At most {self.limits.max_frames} frames are allowed",
                )
            self._part_limit = self.limits.max_frame_bytes
        elif field_name == "audio":
            if self.audio_seen:
                raise AppError(
                    status_code=422,
                    code="validation_error",
                    message="At most 1 audio file is allowed",
                )
            self.audio_seen = True
            self._part_limit = self.limits.max_audio_bytes
        elif field_name == "text":
            self._part_limit = self.limits.max_text_chars * 4
        else:
            self._part_limit = self.limits.max_field_bytes

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        chunk_len = end - start
        if len(self._part_buf) + chunk_len > self._part_limit:
            if self._part_name == "frames":
                msg = f"Each frame must be <= {self.limits.max_frame_bytes // 1024} KB"
            elif self._part_name == "audio":
                msg = f"Audio payload must be <= {self.limits.max_audio_bytes // 1024} KB"
            elif self._part_name == "text":
                msg = f"Text must be <= {self.limits.max_text_chars} characters"
            else:
                msg = f"Field '{self._part_name}' exceeds size limit"
            raise AppError(status_code=413, code="payload_too_large", message=msg)
        self._part_buf.extend(data[start:end])

    def on_part_end(self) -> None:
        if self._part_name == "frames":
            self.frames.append(bytes(self._part_buf))
        elif self._part_name == "audio":
            self.audio = bytes(self._part_buf)
        elif self._part_name == "text":
            decoded = _decode_utf8(self._part_buf, "text")
            if len(decoded) > self.limits.max_text_chars:
                raise AppError(
                    status_code=413,
                    code="payload_too_large",
                    message=f"Text must be <= {self.limits.max_text_chars} characters",
                )
            self.fields["text"] = decoded
        else:
            self.fields[self._part_name] = _decode_utf8(self._part_buf, self._part_name)
        self._part_buf.clear()


async def parse_checkin_payload(
    request: Request,
    limits: LimitsConfig,
) -> ParsedCheckinPayload:
    """Parse check-in multipart or URL-encoded form entirely in memory without disk spooling."""
    content_type_raw = request.headers.get("content-type", "")
    media_type_bytes, params = parse_options_header(content_type_raw.encode("latin-1"))
    media_type = media_type_bytes.decode("latin-1").lower()
    charset_raw = params.get(b"charset", b"utf-8")
    charset = (
        charset_raw.decode("latin-1") if isinstance(charset_raw, bytes) else str(charset_raw)
    )

    if media_type == "multipart/form-data":
        boundary = params.get(b"boundary")
        if not boundary:
            raise AppError(
                status_code=422,
                code="validation_error",
                message="Missing multipart boundary",
            )
        collector = _InMemoryMultipartCollector(charset=charset, limits=limits)
        callbacks: dict[str, Any] = {
            "on_part_begin": collector.on_part_begin,
            "on_part_data": collector.on_part_data,
            "on_part_end": collector.on_part_end,
            "on_header_field": collector.on_header_field,
            "on_header_value": collector.on_header_value,
            "on_header_end": collector.on_header_end,
            "on_headers_finished": collector.on_headers_finished,
        }
        parser = MultipartParser(boundary, callbacks, max_size=limits.max_checkin_bytes)
        total_bytes = 0
        try:
            async for chunk in request.stream():
                if not chunk:
                    continue
                total_bytes += len(chunk)
                if total_bytes > limits.max_checkin_bytes:
                    raise AppError(
                        status_code=413,
                        code="payload_too_large",
                        message=f"Check-in request body exceeds {limits.max_checkin_bytes} byte limit",
                    )
                parser.write(chunk)
            parser.finalize()
            return ParsedCheckinPayload(
                session_id=collector.fields.get("session_id") or None,
                kind=collector.fields.get("kind", "standalone"),
                intervention_id=collector.fields.get("intervention_id") or None,
                frames=collector.frames,
                audio=collector.audio,
                text=collector.fields.get("text"),
                behavior=collector.fields.get("behavior"),
                self_report=collector.fields.get("self_report"),
            )
        except AppError:
            collector.clear_buffers()
            raise
        except (MultipartParseError, ParseError) as exc:
            collector.clear_buffers()
            raise AppError(
                status_code=422,
                code="validation_error",
                message=f"Malformed multipart payload: {exc}",
            ) from exc
        except Exception:
            collector.clear_buffers()
            raise

    if media_type == "application/x-www-form-urlencoded":
        buf = bytearray()
        try:
            async for chunk in request.stream():
                if not chunk:
                    continue
                if len(buf) + len(chunk) > limits.max_checkin_bytes:
                    raise AppError(
                        status_code=413,
                        code="payload_too_large",
                        message=f"Check-in request body exceeds {limits.max_checkin_bytes} byte limit",
                    )
                buf.extend(chunk)
            text_body = _decode_utf8(buf, "body")
            parsed = parse_qs(text_body, keep_blank_values=True)
            for key in parsed:
                if key not in ALLOWED_MULTIPART_FIELDS:
                    raise AppError(
                        status_code=422,
                        code="validation_error",
                        message=f"Unexpected check-in field '{key}'",
                    )
            text_val = parsed["text"][-1] if "text" in parsed else None
            if text_val is not None and len(text_val) > limits.max_text_chars:
                raise AppError(
                    status_code=413,
                    code="payload_too_large",
                    message=f"Text must be <= {limits.max_text_chars} characters",
                )
            for key in ("session_id", "kind", "intervention_id", "behavior", "self_report"):
                if key in parsed and len(parsed[key][-1].encode("utf-8")) > limits.max_field_bytes:
                    raise AppError(
                        status_code=413,
                        code="payload_too_large",
                        message=f"Field '{key}' exceeds size limit",
                    )
            return ParsedCheckinPayload(
                session_id=(parsed["session_id"][-1] if "session_id" in parsed else None) or None,
                kind=parsed["kind"][-1] if "kind" in parsed else "standalone",
                intervention_id=(parsed["intervention_id"][-1] if "intervention_id" in parsed else None) or None,
                text=text_val,
                behavior=parsed["behavior"][-1] if "behavior" in parsed else None,
                self_report=parsed["self_report"][-1] if "self_report" in parsed else None,
            )
        finally:
            buf.clear()

    if media_type == "application/json":
        raise AppError(
            status_code=422,
            code="validation_error",
            message="Check-in requires multipart/form-data or form-urlencoded payload",
        )

    raise AppError(
        status_code=422,
        code="validation_error",
        message="Unsupported or missing Content-Type for check-in",
    )


def parse_self_report_json(raw: str | None) -> dict[str, float] | None:
    """Helper used to parse optional JSON self_report string."""
    if raw is None or not raw.strip():
        return None
    loaded = json.loads(raw)
    if not isinstance(loaded, dict):
        raise ValueError("self_report must be a JSON object")
    return loaded
