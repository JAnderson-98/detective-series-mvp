"""Tests for SQL execution service."""
from unittest.mock import MagicMock, patch
import pytest

from services.sql import execute_sql, get_warehouse_id


class TestGetWarehouseId:
    def test_prefers_starter_warehouse(self):
        import services.sql as sql_mod
        old = sql_mod._warehouse_id
        sql_mod._warehouse_id = None
        try:
            mock_client = MagicMock()
            # Use SimpleNamespace so .name is a real string (MagicMock.name is special)
            from types import SimpleNamespace
            wh1 = SimpleNamespace(id="wh-1", name="My Custom Warehouse")
            wh2 = SimpleNamespace(id="wh-2", name="Starter Warehouse")
            mock_client.warehouses.list.return_value = [wh1, wh2]
            result = get_warehouse_id(mock_client)
            assert result == "wh-2"
        finally:
            sql_mod._warehouse_id = old

    def test_falls_back_to_first(self):
        import services.sql as sql_mod
        old = sql_mod._warehouse_id
        sql_mod._warehouse_id = None
        try:
            mock_client = MagicMock()
            wh1 = MagicMock(id="wh-1", name="My Warehouse")
            mock_client.warehouses.list.return_value = [wh1]
            result = get_warehouse_id(mock_client)
            assert result == "wh-1"
        finally:
            sql_mod._warehouse_id = old

    def test_no_warehouses(self):
        import services.sql as sql_mod
        old = sql_mod._warehouse_id
        sql_mod._warehouse_id = None
        try:
            mock_client = MagicMock()
            mock_client.warehouses.list.return_value = []
            result = get_warehouse_id(mock_client)
            assert result is None
        finally:
            sql_mod._warehouse_id = old

    def test_caches_result(self):
        import services.sql as sql_mod
        old = sql_mod._warehouse_id
        sql_mod._warehouse_id = "cached-id"
        try:
            result = get_warehouse_id()
            assert result == "cached-id"
        finally:
            sql_mod._warehouse_id = old


class TestExecuteSQL:
    def test_returns_rows(self):
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status.state.value = "SUCCEEDED"

        col1 = MagicMock()
        col1.name = "id"
        col2 = MagicMock()
        col2.name = "name"
        mock_resp.manifest.schema.columns = [col1, col2]
        mock_resp.result.data_array = [["1", "Jim"], ["2", "Bob"]]
        mock_client.statement_execution.execute_statement.return_value = mock_resp

        with patch("services.sql._warehouse_id", "wh-123"):
            rows = execute_sql("SELECT * FROM test", mock_client)
            assert len(rows) == 2
            assert rows[0] == {"id": "1", "name": "Jim"}

    def test_empty_result(self):
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status.state.value = "SUCCEEDED"
        mock_resp.manifest = None
        mock_resp.result = None
        mock_client.statement_execution.execute_statement.return_value = mock_resp

        with patch("services.sql._warehouse_id", "wh-123"):
            rows = execute_sql("SELECT 1", mock_client)
            assert rows == []

    def test_failed_statement_raises(self):
        from databricks.sdk.service.sql import StatementState

        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status.state = StatementState.FAILED
        mock_resp.status.error = "Syntax error"
        mock_client.statement_execution.execute_statement.return_value = mock_resp

        with patch("services.sql._warehouse_id", "wh-123"):
            from fastapi import HTTPException
            with pytest.raises(HTTPException) as exc_info:
                execute_sql("INVALID SQL", mock_client)
            assert exc_info.value.status_code == 500

    def test_no_warehouse_raises(self):
        mock_client = MagicMock()
        mock_client.warehouses.list.return_value = []

        with patch("services.sql._warehouse_id", None):
            from fastapi import HTTPException
            with pytest.raises(HTTPException) as exc_info:
                execute_sql("SELECT 1", mock_client)
            assert exc_info.value.status_code == 500

    def test_parameterized_query(self):
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status.state.value = "SUCCEEDED"
        mock_resp.manifest = None
        mock_resp.result = None
        mock_client.statement_execution.execute_statement.return_value = mock_resp

        with patch("services.sql._warehouse_id", "wh-123"):
            execute_sql(
                "SELECT * FROM t WHERE id = :id",
                mock_client,
                parameters={"id": "123"},
            )
            call_kwargs = mock_client.statement_execution.execute_statement.call_args.kwargs
            assert "parameters" in call_kwargs
            assert len(call_kwargs["parameters"]) == 1
