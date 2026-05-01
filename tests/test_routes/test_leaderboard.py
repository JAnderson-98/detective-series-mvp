"""Tests for leaderboard, solve, and scoring routes."""
import pytest
from unittest.mock import patch, MagicMock

import services.leaderboard as lb


class TestSolveCase:
    @patch("routes.leaderboard.execute_sql")
    def test_correct_phase1_guess(self, mock_sql, app_client):
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Jeremy Bower",
            "case_id": "spark-001",
            "phase": 1,
            "attempts": 1,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["correct"] is True
        assert data["phase"] == 1
        assert data["phase_complete"] is True
        assert data["case_complete"] is False
        assert "transition_message" in data

    @patch("routes.leaderboard.execute_sql")
    def test_correct_final_phase_guess(self, mock_sql, app_client):
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "player_name": "TestPlayer",
            "player_id": "pid-test",
            "case_id": "spark-001",
            "phase": 2,
            "attempts": 1,
            "solve_time_seconds": 120,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["correct"] is True
        assert data["case_complete"] is True
        assert "score" in data
        assert data["score"] > 0
        assert "explanation" in data

    @patch("routes.leaderboard.execute_sql")
    def test_wrong_guess(self, mock_sql, app_client):
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "case_id": "spark-001",
            "phase": 1,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["correct"] is False
        assert data["score"] == 0

    @patch("routes.leaderboard.execute_sql")
    def test_wrong_guess_specific_feedback(self, mock_sql, app_client):
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "case_id": "spark-001",
            "phase": 1,
        })
        data = resp.json()
        assert data["correct"] is False
        # Should get specific wrong feedback for Arthur Data
        assert "scene" in data["message"].lower() or "wasn't" in data["message"].lower()

    @patch("routes.leaderboard.execute_sql")
    def test_wrong_guess_generic_feedback(self, mock_sql, app_client):
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Unknown Person",
            "case_id": "spark-001",
            "phase": 1,
        })
        data = resp.json()
        assert data["correct"] is False
        # Generic feedback when suspect not in wrong_suspect_feedback
        assert len(data["message"]) > 0

    @patch("routes.leaderboard.execute_sql")
    def test_case_fallback_to_default(self, mock_sql, app_client):
        # _get_case falls back to first available case
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Jeremy Bower",
            "case_id": "nonexistent-999",
            "phase": 1,
        })
        assert resp.status_code == 200
        # Falls back to spark-001 where Jeremy Bower is correct for phase 1
        assert resp.json()["correct"] is True

    @patch("routes.leaderboard.execute_sql")
    def test_scoring_penalizes_attempts(self, mock_sql, app_client):
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "player_name": "TestPlayer",
            "case_id": "spark-001",
            "phase": 2,
            "attempts": 5,
            "solve_time_seconds": 60,
        })
        data = resp.json()
        assert data["correct"] is True
        # With 4 wrong guesses at -150 each = -600, plus time penalty
        assert data["score"] < 1000
        assert data["first_try"] is False

    @patch("routes.leaderboard.execute_sql")
    def test_scoring_first_try_bonus(self, mock_sql, app_client):
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "player_name": "FirstTryPlayer",
            "player_id": "pid-first",
            "case_id": "spark-001",
            "phase": 2,
            "attempts": 1,
            "solve_time_seconds": 30,
        })
        data = resp.json()
        assert data["first_try"] is True

    @patch("routes.leaderboard.execute_sql")
    def test_score_minimum_100(self, mock_sql, app_client):
        resp = app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "player_name": "SlowPlayer",
            "case_id": "spark-001",
            "phase": 2,
            "attempts": 20,
            "solve_time_seconds": 9999,
        })
        data = resp.json()
        assert data["score"] >= 100


class TestSolveNumber:
    @patch("routes.leaderboard.execute_sql")
    def test_solve_number_wrong_phase_type(self, mock_sql, app_client):
        # spark-001 phases are suspect type, not number
        resp = app_client.post("/api/solve-number", json={
            "answer": 42,
            "case_id": "spark-001",
            "phase": 1,
        })
        assert resp.status_code == 400

    @patch("routes.leaderboard.execute_sql")
    def test_solve_number_invalid_phase(self, mock_sql, app_client):
        resp = app_client.post("/api/solve-number", json={
            "answer": 42,
            "case_id": "spark-001",
            "phase": 99,
        })
        assert resp.status_code == 400


class TestLeaderboard:
    def test_empty_leaderboard(self, app_client):
        resp = app_client.get("/api/leaderboard")
        assert resp.status_code == 200
        assert resp.json()["leaderboard"] == []

    @patch("routes.leaderboard.execute_sql")
    def test_leaderboard_with_scores(self, mock_sql, app_client):
        # Submit a score via solve
        app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "player_name": "Leader1",
            "player_id": "pid-leader1",
            "case_id": "spark-001",
            "phase": 2,
            "attempts": 1,
            "solve_time_seconds": 60,
        })
        resp = app_client.get("/api/leaderboard")
        assert resp.status_code == 200
        board = resp.json()["leaderboard"]
        assert len(board) >= 1
        assert board[0]["display_name"] == "Leader1"

    @patch("routes.leaderboard.execute_sql")
    def test_leaderboard_filter_by_case(self, mock_sql, app_client):
        app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "player_name": "CasePlayer",
            "player_id": "pid-case",
            "case_id": "spark-001",
            "phase": 2,
            "attempts": 1,
        })
        resp = app_client.get("/api/leaderboard", params={"case_id": "spark-001"})
        assert resp.status_code == 200


class TestEventStats:
    def test_stats_empty(self, app_client):
        resp = app_client.get("/api/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_players"] == 0
        assert data["total_solves"] == 0

    @patch("routes.leaderboard.execute_sql")
    def test_stats_after_solve(self, mock_sql, app_client):
        app_client.post("/api/solve", json={
            "suspect_name": "Arthur Data",
            "player_name": "StatsPlayer",
            "player_id": "pid-stats",
            "case_id": "spark-001",
            "phase": 2,
            "attempts": 1,
        })
        resp = app_client.get("/api/stats")
        data = resp.json()
        assert data["total_players"] >= 1
        assert data["total_solves"] >= 1


class TestDeltaLeaderboard:
    @patch("routes.leaderboard.execute_sql")
    def test_delta_leaderboard(self, mock_sql, app_client):
        mock_sql.return_value = [
            {"display_name": "Jim", "total_score": 800, "solve_time_seconds": 60, "cases_solved": 1}
        ]
        resp = app_client.get("/api/delta-leaderboard")
        assert resp.status_code == 200
        assert len(resp.json()["leaderboard"]) == 1

    @patch("routes.leaderboard.execute_sql")
    def test_delta_leaderboard_error(self, mock_sql, app_client):
        mock_sql.side_effect = Exception("Table not found")
        resp = app_client.get("/api/delta-leaderboard")
        assert resp.status_code == 200
        assert resp.json()["leaderboard"] == []


class TestExport:
    def test_export_scores(self, app_client):
        resp = app_client.get("/api/export")
        assert resp.status_code == 200
        data = resp.json()
        assert "scores" in data
        assert "exported_at" in data
