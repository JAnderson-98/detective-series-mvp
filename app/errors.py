"""Unified error handling for the Detective Series app."""
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from pydantic import ValidationError


class AppError(Exception):
    """Application-level error with a machine-readable code."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR", status_code: int = 500):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


# --- Standard error factories ---

def not_found(detail: str = "Resource not found") -> AppError:
    return AppError(detail, code="NOT_FOUND", status_code=404)

def bad_request(detail: str = "Bad request") -> AppError:
    return AppError(detail, code="BAD_REQUEST", status_code=400)

def rate_limited(detail: str = "Too many requests") -> AppError:
    return AppError(detail, code="RATE_LIMITED", status_code=429)

def forbidden(detail: str = "Forbidden") -> AppError:
    return AppError(detail, code="FORBIDDEN", status_code=403)

def query_error(detail: str = "Query failed") -> AppError:
    return AppError(detail, code="QUERY_ERROR", status_code=400)

def service_unavailable(detail: str = "Service unavailable") -> AppError:
    return AppError(detail, code="SERVICE_UNAVAILABLE", status_code=503)


def register_error_handlers(app):
    """Register unified exception handlers on a FastAPI app."""

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.message, "code": exc.code},
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        # Map FastAPI HTTPExceptions to consistent format
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            429: "RATE_LIMITED",
            500: "INTERNAL_ERROR",
        }
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.detail,
                "code": code_map.get(exc.status_code, "ERROR"),
            },
        )

    @app.exception_handler(ValidationError)
    async def validation_error_handler(request: Request, exc: ValidationError):
        messages = "; ".join(e["msg"] for e in exc.errors())
        return JSONResponse(
            status_code=422,
            content={"error": messages, "code": "VALIDATION_ERROR"},
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception):
        import logging
        logging.getLogger("detective").error("Unhandled error: %s: %s", type(exc).__name__, exc)
        return JSONResponse(
            status_code=500,
            content={"error": "An unexpected error occurred", "code": "INTERNAL_ERROR"},
        )
