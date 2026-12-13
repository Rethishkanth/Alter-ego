"""One JSON error envelope for every failure. Exception text never reaches the client."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError, DBUnavailable
from app.core.logging import request_id_var

logger = logging.getLogger("app.errors")


def _envelope(status: int, code: str, message: str, retryable: bool, **extra) -> JSONResponse:
    error = {"code": code, "message": message, "retryable": retryable,
             "request_id": request_id_var.get(), **extra}
    return JSONResponse(status_code=status, content={"error": error})


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        logger.warning("app_error code=%s detail=%s", exc.code, exc.detail)
        return _envelope(exc.http_status, exc.code, exc.user_message, exc.retryable)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        fields = [".".join(str(p) for p in err.get("loc", ())) for err in exc.errors()]
        return _envelope(422, "VALIDATION_ERROR", "Some fields are invalid.", False, fields=fields)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            code = "NOT_FOUND"
        elif exc.status_code == 405:
            code = "METHOD_NOT_ALLOWED"
        else:
            code = f"HTTP_{exc.status_code}"
        message = "Not found." if exc.status_code == 404 else "Request could not be processed."
        return _envelope(exc.status_code, code, message, False)

    @app.exception_handler(OperationalError)
    async def _db(request: Request, exc: OperationalError):
        logger.error("db_unavailable: %s", type(exc).__name__)
        err = DBUnavailable()
        return _envelope(err.http_status, err.code, err.user_message, err.retryable)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        logger.error("unhandled_exception", exc_info=exc)
        return _envelope(500, "INTERNAL", AppError.user_message, True)
