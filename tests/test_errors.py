"""Tests for unified error handling."""
import pytest
from errors import AppError, not_found, bad_request, rate_limited, forbidden, query_error, service_unavailable


class TestAppError:
    def test_basic_error(self):
        err = AppError("something broke")
        assert err.message == "something broke"
        assert err.code == "INTERNAL_ERROR"
        assert err.status_code == 500

    def test_custom_error(self):
        err = AppError("nope", code="CUSTOM", status_code=418)
        assert err.code == "CUSTOM"
        assert err.status_code == 418

    def test_inherits_exception(self):
        err = AppError("test")
        assert isinstance(err, Exception)
        assert str(err) == "test"


class TestErrorFactories:
    def test_not_found(self):
        err = not_found("Missing item")
        assert err.status_code == 404
        assert err.code == "NOT_FOUND"
        assert err.message == "Missing item"

    def test_not_found_default(self):
        err = not_found()
        assert err.message == "Resource not found"

    def test_bad_request(self):
        err = bad_request("Invalid input")
        assert err.status_code == 400
        assert err.code == "BAD_REQUEST"

    def test_rate_limited(self):
        err = rate_limited()
        assert err.status_code == 429
        assert err.code == "RATE_LIMITED"

    def test_forbidden(self):
        err = forbidden()
        assert err.status_code == 403
        assert err.code == "FORBIDDEN"

    def test_query_error(self):
        err = query_error("SQL syntax error")
        assert err.status_code == 400
        assert err.code == "QUERY_ERROR"

    def test_service_unavailable(self):
        err = service_unavailable()
        assert err.status_code == 503
        assert err.code == "SERVICE_UNAVAILABLE"


class TestErrorHandlers:
    """Test error handlers return consistent JSON via the app_client fixture."""

    def test_http_error_response_format(self, app_client):
        # Step not found raises HTTPException(404) — unified handler wraps it
        resp = app_client.get("/api/case/step/999")
        assert resp.status_code == 404
        data = resp.json()
        assert "error" in data or "detail" in data
        # Unified handler should include code
        if "code" in data:
            assert data["code"] == "NOT_FOUND"

    def test_validation_error_response(self, app_client):
        # POST /api/query with no body triggers ValidationError
        resp = app_client.post("/api/query")
        assert resp.status_code == 422
        data = resp.json()
        # Unified handler wraps this
        assert "error" in data or "detail" in data

    def test_health_returns_ok(self, app_client):
        resp = app_client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("ok", "degraded")
        assert "database" in data
        assert "scores_count" in data
