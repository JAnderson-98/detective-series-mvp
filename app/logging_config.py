"""Structured logging configuration for the Detective Series app."""
import logging
import json
import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


# --- JSON Formatter ---

class JSONFormatter(logging.Formatter):
    """Emit log records as single-line JSON for easy parsing in Databricks Apps logs."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "ts": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info and record.exc_info[0]:
            log_entry["exc_type"] = record.exc_info[0].__name__
            log_entry["exc_msg"] = str(record.exc_info[1])
        # Include any extra fields passed via logger.info("msg", extra={...})
        for key in ("method", "path", "status", "duration_ms", "component"):
            if hasattr(record, key):
                log_entry[key] = getattr(record, key)
        return json.dumps(log_entry, default=str)


def setup_logging():
    """Configure structured logging for the application."""
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    # Quiet noisy third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    return logging.getLogger("detective")


# --- Request Timing Middleware ---

class RequestTimingMiddleware(BaseHTTPMiddleware):
    """Log method, path, status code, and duration for every request."""

    def __init__(self, app, logger: logging.Logger = None):
        super().__init__(app)
        self.logger = logger or logging.getLogger("detective.http")

    async def dispatch(self, request: Request, call_next):
        # Skip logging for static assets
        path = request.url.path
        if path.startswith("/assets/") or path.endswith((".js", ".css", ".ico", ".png")):
            return await call_next(request)

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 1)

        self.logger.info(
            "%s %s %s %.1fms",
            request.method, path, response.status_code, duration_ms,
            extra={
                "method": request.method,
                "path": path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response
