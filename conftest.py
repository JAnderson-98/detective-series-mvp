"""Shared test fixtures for the Detective Series app."""
import json
import os
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# --- Sample case data matching the real schema ---

SAMPLE_CASE = {
    "case_id": "spark-001",
    "neighbourhood": "Lakeview City Library",
    "title": "The Missing Spark Trophy",
    "season": 1,
    "episode": 1,
    "difficulty": "Intermediate",
    "max_score": 1000,
    "features_covered": ["SQL Queries", "Catalog Browsing"],
    "briefing": {
        "headline": "URGENT: The Golden Spark Trophy Has Been Stolen",
        "narrative": "The trophy has been stolen from the City Library.",
        "chief_says": "This isn't just a theft, detective.",
    },
    "suspects": [
        {"name": "Jeremy Bower", "role": "Local resident", "motive": "Dispute with organisers."},
        {"name": "Arthur Data", "role": "Tech executive", "motive": "Competitive."},
    ],
    "phases": [
        {
            "phase_id": 1,
            "label": "Find the Thief",
            "correct_suspect": "Jeremy Bower",
            "wrong_suspect_feedback": {
                "Arthur Data": "Arthur wasn't at the scene.",
            },
            "solution_explanation": "Jeremy was identified via scooter records.",
            "transition_message": "Jeremy confesses he was hired. Follow the money!",
        },
        {
            "phase_id": 2,
            "label": "Find the Mastermind",
            "correct_suspect": "Arthur Data",
            "wrong_suspect_feedback": {
                "Jeremy Bower": "Jeremy already confessed he was hired.",
            },
            "solution_explanation": "Arthur paid Jeremy 50,000 coins.",
        },
    ],
    "correct_suspect": "Jeremy Bower",
    "solution_explanation": "Jeremy stole the trophy, hired by Arthur Data.",
    "investigation_steps": [
        {
            "step_id": 1,
            "title": "Review the Police Report",
            "instruction": "Run: SELECT * FROM challenge_reports",
            "hint": "Try: SELECT * FROM challenge_reports WHERE event = 'theft'",
            "reveal": "The report confirms a lime green scooter was seen fleeing.",
        },
        {
            "step_id": 2,
            "title": "Check Scooter Records",
            "instruction": "Find the lime green Turbo 2000 owner.",
            "hint": "Try: SELECT * FROM scooter_licenses WHERE color = 'Lime Green'",
            "reveal": "Jeremy Bower owns the matching scooter.",
        },
    ],
    "phase_2_steps": [
        {
            "step_id": 3,
            "title": "Follow the Money",
            "instruction": "Check financial transactions for Jeremy.",
            "hint": "Try: SELECT * FROM financial_transactions WHERE recipient = 'Jeremy Bower'",
            "reveal": "Arthur Data sent 50,000 coins to Jeremy.",
        },
    ],
    "data_generation": {
        "tables": [
            {"name": "workspace.default.challenge_reports", "row_count": 10},
            {"name": "workspace.default.scooter_licenses", "row_count": 50},
        ]
    },
}


@pytest.fixture
def sample_cases():
    """Return a dict of sample case data."""
    return {"spark-001": SAMPLE_CASE}


@pytest.fixture
def temp_db(tmp_path):
    """Create a temporary SQLite database for leaderboard tests."""
    db_path = str(tmp_path / "test_leaderboard.db")
    # Patch the config before importing leaderboard
    with patch("config.LEADERBOARD_DB", db_path):
        # Re-import to pick up the patched path
        import services.leaderboard as lb
        lb.LEADERBOARD_DB = db_path
        lb.init_db()
        yield db_path
        lb.LEADERBOARD_DB = db_path


@pytest.fixture
def mock_execute_sql():
    """Mock execute_sql that returns configurable results."""
    mock = MagicMock()
    mock.return_value = []
    return mock


@pytest.fixture
def mock_workspace_client():
    """Mock Databricks WorkspaceClient."""
    mock_client = MagicMock()
    mock_client.config.host = "https://test-workspace.cloud.databricks.com"
    mock_client.config.token = "test-token-123"

    # Mock warehouse
    mock_wh = MagicMock()
    mock_wh.id = "test-warehouse-id"
    mock_wh.name = "Starter Warehouse"
    mock_client.warehouses.list.return_value = [mock_wh]

    return mock_client


@pytest.fixture(autouse=True)
def reset_rate_limits():
    """Clear rate limiter state between tests."""
    import services.leaderboard as lb
    lb._rate_limits.clear()
    yield
    lb._rate_limits.clear()


@pytest.fixture
def app_client(sample_cases, tmp_path):
    """Create a FastAPI TestClient with mocked dependencies."""
    db_path = str(tmp_path / "test.db")

    with (
        patch("services.sql.WorkspaceClient") as mock_wc_cls,
        patch("services.sql._client", None),
        patch("services.sql._warehouse_id", None),
        patch("config.LEADERBOARD_DB", db_path),
    ):
        mock_client = MagicMock()
        mock_client.config.host = "https://test.cloud.databricks.com"
        mock_client.config.token = "test-token"
        mock_wh = MagicMock()
        mock_wh.id = "wh-123"
        mock_wh.name = "Starter Warehouse"
        mock_client.warehouses.list.return_value = [mock_wh]
        mock_wc_cls.return_value = mock_client

        # Initialize the leaderboard DB with patched path
        import services.leaderboard as lb
        lb.LEADERBOARD_DB = db_path
        lb.init_db()

        # Import and configure routes with test data
        from routes import cases as cases_router
        from routes import query as query_router
        from routes import leaderboard as leaderboard_router

        cases_router.init(sample_cases, "spark-001", "wh-123", "genie-space-123", mock_client)
        query_router.init("genie-space-123")
        leaderboard_router.init(sample_cases, "spark-001")

        # Import app after patching
        from main import app
        client = TestClient(app, raise_server_exceptions=False)
        yield client
