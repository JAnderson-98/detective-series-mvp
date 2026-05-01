"""Tests for simple endpoints (health, validate-name)."""


class TestHealth:
    def test_health_ok(self, app_client):
        resp = app_client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("ok", "degraded")
        assert "warehouse" in data
        assert "genie" in data
        assert "database" in data
        assert "scores_count" in data
        assert "cases_loaded" in data
        # Should not expose internal IDs or tokens
        assert "warehouse_id" not in data
        assert "token" not in data
        assert "space_id" not in data


class TestValidateName:
    def test_valid_name(self, app_client):
        resp = app_client.post("/api/validate-name", json={"name": "Detective42"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is True
        assert data["name"] == "Detective42"

    def test_invalid_name_too_short(self, app_client):
        resp = app_client.post("/api/validate-name", json={"name": "A"})
        data = resp.json()
        assert data["valid"] is False
        assert "error" in data

    def test_invalid_name_special_chars(self, app_client):
        resp = app_client.post("/api/validate-name", json={"name": "H@cker!"})
        data = resp.json()
        assert data["valid"] is False

    def test_reserved_name(self, app_client):
        resp = app_client.post("/api/validate-name", json={"name": "admin"})
        data = resp.json()
        assert data["valid"] is False

    def test_empty_name(self, app_client):
        resp = app_client.post("/api/validate-name", json={"name": ""})
        data = resp.json()
        assert data["valid"] is False

    def test_missing_name_field(self, app_client):
        resp = app_client.post("/api/validate-name", json={})
        data = resp.json()
        assert data["valid"] is False
