"""Tests for case investigation routes."""
import pytest
from unittest.mock import patch, MagicMock


class TestListCases:
    def test_returns_all_cases(self, app_client):
        resp = app_client.get("/api/cases")
        assert resp.status_code == 200
        data = resp.json()
        assert "cases" in data
        assert len(data["cases"]) == 1
        assert data["cases"][0]["case_id"] == "spark-001"
        assert data["cases"][0]["title"] == "The Missing Spark Trophy"

    def test_case_list_includes_metadata(self, app_client):
        resp = app_client.get("/api/cases")
        case = resp.json()["cases"][0]
        assert "difficulty" in case
        assert "neighbourhood" in case


class TestGetCase:
    def test_get_case_briefing(self, app_client):
        resp = app_client.get("/api/case", params={"case_id": "spark-001"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["case_id"] == "spark-001"
        assert "briefing" in data
        assert "suspects" in data
        assert data["total_steps"] == 2
        assert data["total_phase_2_steps"] == 1

    def test_case_does_not_leak_solution(self, app_client):
        resp = app_client.get("/api/case", params={"case_id": "spark-001"})
        data = resp.json()
        # correct_suspect should NOT be in the response
        assert "correct_suspect" not in data
        # Phases should not expose correct_suspect
        for phase in data.get("phases", []):
            assert "correct_suspect" not in phase
            assert "wrong_suspect_feedback" not in phase

    def test_unknown_case_falls_back_to_default(self, app_client):
        # _get_case falls back to first case when unknown ID is passed
        resp = app_client.get("/api/case", params={"case_id": "nonexistent-999"})
        assert resp.status_code == 200
        assert resp.json()["case_id"] == "spark-001"

    def test_default_case_returned(self, app_client):
        resp = app_client.get("/api/case")
        assert resp.status_code == 200
        assert resp.json()["case_id"] == "spark-001"


class TestGetStep:
    def test_get_step(self, app_client):
        resp = app_client.get("/api/case/step/1", params={"case_id": "spark-001"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["step_id"] == 1
        assert "title" in data
        assert "instruction" in data
        # Should NOT include hint or reveal
        assert "hint" not in data
        assert "reveal" not in data

    def test_step_not_found(self, app_client):
        resp = app_client.get("/api/case/step/999")
        assert resp.status_code == 404

    def test_phase_2_step_accessible(self, app_client):
        resp = app_client.get("/api/case/step/3", params={"case_id": "spark-001"})
        assert resp.status_code == 200
        assert resp.json()["step_id"] == 3


class TestGetHint:
    def test_get_hint(self, app_client):
        resp = app_client.post("/api/case/step/1/hint", json={"case_id": "spark-001"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["step_id"] == 1
        assert "hint" in data
        assert data["cost"] == 50

    def test_hint_strips_try_prefix(self, app_client):
        resp = app_client.post("/api/case/step/1/hint", json={"case_id": "spark-001"})
        hint = resp.json()["hint"]
        assert not hint.startswith("Try: ")
        assert not hint.startswith("Try:")

    def test_hint_not_found(self, app_client):
        resp = app_client.post("/api/case/step/999/hint", json={})
        assert resp.status_code == 404

    def test_hint_tracks_usage(self, app_client):
        resp = app_client.post("/api/case/step/1/hint", json={
            "case_id": "spark-001", "player_id": "pid-test"
        })
        assert resp.status_code == 200


class TestGetReveal:
    def test_get_reveal(self, app_client):
        resp = app_client.get("/api/case/step/1/reveal", params={"case_id": "spark-001"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["step_id"] == 1
        assert "reveal" in data

    def test_reveal_not_found(self, app_client):
        resp = app_client.get("/api/case/step/999/reveal")
        assert resp.status_code == 404


class TestEvidenceRoom:
    @patch("routes.cases.execute_sql")
    def test_evidence_room(self, mock_sql, app_client):
        mock_sql.side_effect = [
            [{"cnt": 10}],  # COUNT for first table
            [{"col_name": "id", "data_type": "INT"}],  # DESCRIBE for first table
            [{"cnt": 50}],  # COUNT for second table
            [{"col_name": "id", "data_type": "INT"}],  # DESCRIBE for second table
        ]
        resp = app_client.get("/api/evidence/spark-001")
        assert resp.status_code == 200
        data = resp.json()
        assert data["case_id"] == "spark-001"
        assert len(data["tables"]) == 2

    def test_evidence_room_unknown_case_falls_back(self, app_client):
        # _get_case falls back to first case
        resp = app_client.get("/api/evidence/nonexistent-999")
        # Falls back to spark-001 which has data_generation tables
        assert resp.status_code == 200
