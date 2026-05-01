"""Tests for leaderboard service — SQLite, rate limiting, scoring."""
import sqlite3
import time
from unittest.mock import patch, MagicMock

import pytest

import services.leaderboard as lb


class TestRateLimiter:
    def setup_method(self):
        lb._rate_limits.clear()

    def test_first_request_allowed(self):
        assert lb.check_rate_limit("test-key", window=10, max_hits=2) is True

    def test_within_limit(self):
        assert lb.check_rate_limit("test-key", window=10, max_hits=3) is True
        assert lb.check_rate_limit("test-key", window=10, max_hits=3) is True
        assert lb.check_rate_limit("test-key", window=10, max_hits=3) is True

    def test_exceeds_limit(self):
        for _ in range(2):
            lb.check_rate_limit("test-key", window=10, max_hits=2)
        assert lb.check_rate_limit("test-key", window=10, max_hits=2) is False

    def test_different_keys_independent(self):
        for _ in range(2):
            lb.check_rate_limit("key-a", window=10, max_hits=2)
        assert lb.check_rate_limit("key-a", window=10, max_hits=2) is False
        assert lb.check_rate_limit("key-b", window=10, max_hits=2) is True

    def test_window_reset(self):
        lb.check_rate_limit("test-key", window=0.1, max_hits=1)
        assert lb.check_rate_limit("test-key", window=0.1, max_hits=1) is False
        time.sleep(0.15)
        assert lb.check_rate_limit("test-key", window=0.1, max_hits=1) is True


class TestSQLiteDB:
    def test_init_creates_tables(self, temp_db):
        conn = sqlite3.connect(temp_db)
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = {t[0] for t in tables}
        assert "scores" in table_names
        assert "hints_used" in table_names
        conn.close()

    def test_scores_schema(self, temp_db):
        conn = sqlite3.connect(temp_db)
        cols = conn.execute("PRAGMA table_info(scores)").fetchall()
        col_names = {c[1] for c in cols}
        assert "player_id" in col_names
        assert "player_name" in col_names
        assert "case_id" in col_names
        assert "score" in col_names
        assert "solve_time_seconds" in col_names
        assert "first_try" in col_names
        conn.close()

    def test_get_db_context_manager(self, temp_db):
        lb.LEADERBOARD_DB = temp_db
        with lb.get_db() as db:
            db.execute(
                "INSERT INTO scores (player_id, player_name, case_id, score, submitted_at) VALUES (?, ?, ?, ?, ?)",
                ("pid-1", "Jim", "spark-001", 800, "2025-01-01T00:00:00Z"),
            )
        with lb.get_db() as db:
            row = db.execute("SELECT * FROM scores WHERE player_id = 'pid-1'").fetchone()
            assert row is not None
            assert row["score"] == 800


class TestSaveScore:
    def test_save_new_score(self, temp_db):
        lb.LEADERBOARD_DB = temp_db
        lb.save_score(
            case_id="spark-001", score=800, solve_time=120, attempts=1,
            player_name="Jim", player_id="pid-1", user_email="jim@test.com",
            first_try=True, execute_sql_fn=None,
        )
        with lb.get_db() as db:
            row = db.execute("SELECT * FROM scores WHERE player_id = 'pid-1'").fetchone()
            assert row["score"] == 800
            assert row["first_try"] == 1

    def test_higher_score_updates(self, temp_db):
        lb.LEADERBOARD_DB = temp_db
        lb.save_score("spark-001", 500, 120, 2, "Jim", "pid-1", "jim@test.com", False)
        lb.save_score("spark-001", 900, 60, 1, "Jim", "pid-1", "jim@test.com", True)
        with lb.get_db() as db:
            row = db.execute("SELECT * FROM scores WHERE player_id = 'pid-1'").fetchone()
            assert row["score"] == 900

    def test_lower_score_does_not_update(self, temp_db):
        lb.LEADERBOARD_DB = temp_db
        lb.save_score("spark-001", 900, 60, 1, "Jim", "pid-1", "jim@test.com", True)
        lb.save_score("spark-001", 500, 120, 2, "Jim", "pid-1", "jim@test.com", False)
        with lb.get_db() as db:
            row = db.execute("SELECT * FROM scores WHERE player_id = 'pid-1'").fetchone()
            assert row["score"] == 900

    def test_different_cases_separate(self, temp_db):
        lb.LEADERBOARD_DB = temp_db
        lb.save_score("spark-001", 800, 60, 1, "Jim", "pid-1", "jim@test.com", True)
        lb.save_score("impostor-002", 700, 90, 2, "Jim", "pid-1", "jim@test.com", False)
        with lb.get_db() as db:
            rows = db.execute("SELECT * FROM scores WHERE player_id = 'pid-1'").fetchall()
            assert len(rows) == 2

    def test_save_with_delta(self, temp_db):
        lb.LEADERBOARD_DB = temp_db
        mock_sql = MagicMock()
        lb.save_score("spark-001", 800, 60, 1, "Jim", "pid-1", "jim@test.com", True, mock_sql)
        mock_sql.assert_called_once()  # Delta save was attempted


class TestDeltaPersistence:
    def test_ensure_delta_table_exists(self):
        mock_sql = MagicMock(return_value=[{"cnt": 5}])
        assert lb.ensure_delta_table(mock_sql) is True

    def test_ensure_delta_table_creates(self):
        mock_sql = MagicMock(side_effect=[Exception("not found"), None])
        assert lb.ensure_delta_table(mock_sql) is True
        assert mock_sql.call_count == 2

    def test_ensure_delta_table_fails(self):
        mock_sql = MagicMock(side_effect=Exception("no permissions"))
        assert lb.ensure_delta_table(mock_sql) is False

    def test_restore_from_delta(self, temp_db):
        lb.LEADERBOARD_DB = temp_db
        mock_sql = MagicMock(return_value=[
            {"player_id": "pid-1", "player_name": "Jim", "case_id": "spark-001",
             "score": "800", "solve_time_seconds": "60", "attempts": "1",
             "first_try": "1", "submitted_at": "2025-01-01T00:00:00Z"},
        ])
        lb.restore_from_delta(mock_sql)
        with lb.get_db() as db:
            row = db.execute("SELECT * FROM scores WHERE player_id = 'pid-1'").fetchone()
            assert row is not None
            assert row["score"] == 800

    def test_restore_empty_delta(self, temp_db):
        lb.LEADERBOARD_DB = temp_db
        mock_sql = MagicMock(return_value=[])
        lb.restore_from_delta(mock_sql)
        with lb.get_db() as db:
            rows = db.execute("SELECT * FROM scores").fetchall()
            assert len(rows) == 0
