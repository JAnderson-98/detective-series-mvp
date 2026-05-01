"""Tests for SQL query and Genie routes."""
import pytest
from unittest.mock import patch, MagicMock


class TestRunQuery:
    @patch("routes.query.execute_sql")
    def test_select_query(self, mock_sql, app_client):
        mock_sql.return_value = [{"id": "1", "name": "Test"}]
        resp = app_client.post("/api/query", json={"sql": "SELECT * FROM challenge_reports"})
        assert resp.status_code == 200
        data = resp.json()
        assert "columns" in data
        assert "rows" in data
        assert len(data["rows"]) == 1

    @patch("routes.query.execute_sql")
    def test_describe_allowed(self, mock_sql, app_client):
        mock_sql.return_value = [{"col_name": "id", "data_type": "INT"}]
        resp = app_client.post("/api/query", json={"sql": "DESCRIBE challenge_reports"})
        assert resp.status_code == 200

    @patch("routes.query.execute_sql")
    def test_show_allowed(self, mock_sql, app_client):
        mock_sql.return_value = [{"tableName": "test"}]
        resp = app_client.post("/api/query", json={"sql": "SHOW TABLES"})
        assert resp.status_code == 200

    def test_insert_blocked(self, app_client):
        resp = app_client.post("/api/query", json={"sql": "INSERT INTO test VALUES (1)"})
        assert resp.status_code == 400
        assert "SELECT" in resp.json()["error"]

    def test_drop_blocked(self, app_client):
        resp = app_client.post("/api/query", json={"sql": "DROP TABLE challenge_reports"})
        assert resp.status_code == 400

    def test_delete_blocked(self, app_client):
        resp = app_client.post("/api/query", json={"sql": "DELETE FROM challenge_reports"})
        assert resp.status_code == 400

    def test_update_blocked(self, app_client):
        resp = app_client.post("/api/query", json={"sql": "UPDATE challenge_reports SET id = 1"})
        assert resp.status_code == 400

    def test_information_schema_blocked(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "SELECT * FROM information_schema.tables"
        })
        assert resp.status_code == 400
        assert "system tables" in resp.json()["error"].lower() or "restricted" in resp.json()["error"].lower()

    def test_system_tables_blocked(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "SELECT * FROM system.billing.usage"
        })
        assert resp.status_code == 400

    def test_leaderboard_table_blocked(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "SELECT * FROM detective_leaderboard"
        })
        assert resp.status_code == 400

    @patch("routes.query.execute_sql")
    def test_query_error_returns_400(self, mock_sql, app_client):
        mock_sql.side_effect = Exception("Something unexpected")
        resp = app_client.post("/api/query", json={"sql": "SELECT * FROM challenge_reports"})
        assert resp.status_code == 400
        assert "Query error" in resp.json()["error"]

    @patch("routes.query.execute_sql")
    def test_friendly_table_not_found(self, mock_sql, app_client):
        mock_sql.side_effect = Exception("[TABLE_OR_VIEW_NOT_FOUND] Table or view not found: foo")
        resp = app_client.post("/api/query", json={"sql": "SELECT * FROM challenge_reports"})
        assert resp.status_code == 400
        assert "Evidence Room" in resp.json()["error"]

    @patch("routes.query.execute_sql")
    def test_friendly_column_not_found(self, mock_sql, app_client):
        mock_sql.side_effect = Exception("[UNRESOLVED_COLUMN.WITH_SUGGESTION] Column 'naem' not found")
        resp = app_client.post("/api/query", json={"sql": "SELECT * FROM challenge_reports"})
        assert resp.status_code == 400
        assert "column" in resp.json()["error"].lower()

    @patch("routes.query.execute_sql")
    def test_friendly_syntax_error(self, mock_sql, app_client):
        mock_sql.side_effect = Exception("[PARSE_SYNTAX_ERROR] Syntax error at line 1")
        resp = app_client.post("/api/query", json={"sql": "SELECT * FROM challenge_reports"})
        assert resp.status_code == 400
        assert "syntax" in resp.json()["error"].lower()

    def test_empty_body_rejected(self, app_client):
        resp = app_client.post("/api/query")
        assert resp.status_code == 422

    def test_empty_sql_rejected(self, app_client):
        resp = app_client.post("/api/query", json={"sql": ""})
        assert resp.status_code == 400

    def test_whitespace_only_rejected(self, app_client):
        resp = app_client.post("/api/query", json={"sql": "   \n\t  "})
        assert resp.status_code == 400


class TestQueryGuardrails:
    """Tests for SQL injection prevention guardrails."""

    # --- Semicolon blocking ---

    def test_semicolon_stacking_blocked(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "SELECT 1; DROP TABLE scores"
        })
        assert resp.status_code == 400
        assert "Multiple statements" in resp.json()["error"]

    def test_trailing_semicolon_blocked(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "SELECT * FROM challenge_reports;"
        })
        assert resp.status_code == 400

    # --- Comment injection ---

    def test_block_comment_hiding_drop(self, app_client):
        """Block comment before DROP should still be caught."""
        resp = app_client.post("/api/query", json={
            "sql": "/* harmless */ DROP TABLE challenge_reports"
        })
        assert resp.status_code == 400
        assert "SELECT" in resp.json()["error"]

    def test_block_comment_hiding_insert(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "/**/INSERT INTO scores VALUES (1, 'hack')"
        })
        assert resp.status_code == 400

    def test_line_comment_hiding_drop(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "-- just a comment\nDROP TABLE challenge_reports"
        })
        assert resp.status_code == 400

    def test_block_comment_hiding_system_table(self, app_client):
        """System table reference inside a comment-obfuscated query."""
        resp = app_client.post("/api/query", json={
            "sql": "SELECT * FROM /* sneaky */ information_schema.tables"
        })
        assert resp.status_code == 400

    @patch("routes.query.execute_sql")
    def test_legitimate_select_with_comment_passes(self, mock_sql, app_client):
        """A normal SELECT with an inline comment should still work."""
        mock_sql.return_value = [{"cnt": 5}]
        resp = app_client.post("/api/query", json={
            "sql": "SELECT COUNT(*) as cnt /* count rows */ FROM challenge_reports"
        })
        assert resp.status_code == 200

    # --- Whitespace tricks ---

    @patch("routes.query.execute_sql")
    def test_leading_whitespace_select(self, mock_sql, app_client):
        """Leading whitespace/newlines before SELECT should pass."""
        mock_sql.return_value = [{"id": "1"}]
        resp = app_client.post("/api/query", json={
            "sql": "  \n\t  SELECT * FROM challenge_reports"
        })
        assert resp.status_code == 200

    def test_mixed_whitespace_hiding_drop(self, app_client):
        """Unusual whitespace before a DML keyword should be caught."""
        resp = app_client.post("/api/query", json={
            "sql": "\t\n  DROP TABLE challenge_reports"
        })
        assert resp.status_code == 400

    # --- Combined attacks ---

    def test_comment_plus_semicolon(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "SELECT 1 /* ; */ ; DROP TABLE scores"
        })
        assert resp.status_code == 400

    def test_nested_block_comments(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "/* /* nested */ */ DELETE FROM scores"
        })
        assert resp.status_code == 400

    def test_comment_only_query(self, app_client):
        resp = app_client.post("/api/query", json={
            "sql": "/* just a comment */"
        })
        assert resp.status_code == 400


class TestRateLimiting:
    @patch("routes.query.check_rate_limit", return_value=False)
    def test_query_rate_limited(self, mock_rl, app_client):
        resp = app_client.post("/api/query", json={"sql": "SELECT 1"})
        assert resp.status_code == 429

    @patch("routes.query.check_rate_limit", return_value=False)
    def test_genie_rate_limited(self, mock_rl, app_client):
        resp = app_client.post("/api/genie", json={"question": "What tables?"})
        assert resp.status_code == 429


class TestListTables:
    @patch("routes.query.execute_sql")
    def test_list_tables(self, mock_sql, app_client):
        mock_sql.return_value = [
            {"tableName": "challenge_reports"},
            {"tableName": "scooter_licenses"},
            {"tableName": "player_scores"},
        ]
        resp = app_client.get("/api/tables")
        assert resp.status_code == 200
        tables = resp.json()["tables"]
        # player_scores should be filtered out
        assert "player_scores" not in tables
        assert "challenge_reports" in tables

    @patch("routes.query.execute_sql")
    def test_list_tables_error(self, mock_sql, app_client):
        mock_sql.side_effect = Exception("Warehouse offline")
        resp = app_client.get("/api/tables")
        assert resp.status_code == 200
        assert resp.json()["tables"] == []


class TestTableSchema:
    @patch("routes.query.execute_sql")
    def test_describe_allowed_table(self, mock_sql, app_client):
        mock_sql.return_value = [{"col_name": "id", "data_type": "INT"}]
        resp = app_client.get("/api/tables/challenge_reports/schema")
        assert resp.status_code == 200
        assert resp.json()["table"] == "challenge_reports"

    def test_describe_disallowed_table(self, app_client):
        resp = app_client.get("/api/tables/secret_table/schema")
        assert resp.status_code == 404
