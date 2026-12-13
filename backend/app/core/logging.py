"""Structured JSON logging and per-request context."""
from __future__ import annotations

import hashlib
import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_STD_ATTRS = set(logging.LogRecord("x", 0, "x", 0, "", (), None).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        for key, value in record.__dict__.items():
            if key not in _STD_ATTRS and key not in payload:
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    for h in list(root.handlers):
        if getattr(h, "_ae_handler", False):
            root.removeHandler(h)
    handler = logging.StreamHandler(sys.stdout)
    handler._ae_handler = True  # type: ignore[attr-defined]
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level.upper())


class RequestContextMiddleware:
    """Pure ASGI middleware: request id, X-Request-ID header, one log line per request."""

    def __init__(self, app):
        self.app = app
        self.log = logging.getLogger("app.request")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        rid = uuid.uuid4().hex[:16]
        token = request_id_var.set(rid)
        started = time.perf_counter()
        status = {"code": 500}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", rid.encode()))
                message = {**message, "headers": headers}
            await send(message)

        try:
            try:
                await self.app(scope, receive, send_wrapper)
            except Exception as exc:  # last-resort envelope so the 500 carries a request id
                logging.getLogger("app.errors").error("unhandled_exception", exc_info=exc)
                from starlette.responses import JSONResponse
                body = {"error": {"code": "INTERNAL", "message": "Something went wrong on our side.",
                                  "retryable": True, "request_id": rid}}
                await JSONResponse(body, status_code=500)(scope, receive, send_wrapper)
        finally:
            headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
            sid = headers.get("x-session-id")
            session_hash = hashlib.sha256(sid.encode()).hexdigest()[:8] if sid else None
            route = scope.get("route")
            self.log.info("request", extra={
                "route": getattr(route, "path", scope.get("path")), "method": scope.get("method"),
                "status": status["code"], "latency_ms": int((time.perf_counter() - started) * 1000),
                "session_hash": session_hash})
            request_id_var.reset(token)
