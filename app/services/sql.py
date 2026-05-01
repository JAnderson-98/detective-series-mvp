"""SQL execution and workspace client management."""
import logging
import os
from fastapi import HTTPException
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState
from config import CATALOG, SCHEMA

logger = logging.getLogger("detective.sql")


# Module-level state
_client: WorkspaceClient | None = None
_warehouse_id: str | None = None


def get_workspace_client() -> WorkspaceClient:
    global _client
    if _client is None:
        _client = WorkspaceClient()
    return _client


def get_warehouse_id(client: WorkspaceClient = None) -> str | None:
    """Find an available SQL warehouse."""
    global _warehouse_id
    if _warehouse_id:
        return _warehouse_id
    c = client or get_workspace_client()
    warehouses = list(c.warehouses.list())
    for wh in warehouses:
        if "starter" in wh.name.lower():
            _warehouse_id = wh.id
            return _warehouse_id
    for wh in warehouses:
        _warehouse_id = wh.id
        return _warehouse_id
    return None



def execute_sql(statement: str, client=None, wh_id=None, parameters=None):
    """Execute SQL and return results. Supports parameterized queries."""
    c = client or get_workspace_client()
    wid = wh_id or get_warehouse_id(c)
    if not wid:
        raise HTTPException(status_code=500, detail="No SQL warehouse available")

    kwargs = dict(
        warehouse_id=wid,
        statement=statement,
        catalog=CATALOG,
        schema=SCHEMA,
        wait_timeout="30s",
    )
    if parameters:
        from databricks.sdk.service.sql import StatementParameterListItem
        kwargs["parameters"] = [
            StatementParameterListItem(name=k, value=str(v))
            for k, v in parameters.items()
        ]

    try:
        resp = c.statement_execution.execute_statement(**kwargs)
    except Exception as e:
        err_msg = str(e).lower()
        if "timeout" in err_msg or "timed out" in err_msg:
            logger.warning("Warehouse query timed out — may be cold-starting")
            raise HTTPException(
                status_code=503,
                detail="The SQL warehouse is waking up — this can take 30-60 seconds on first use. Please try again in a moment.",
            )
        raise

    if resp.status.state == StatementState.FAILED:
        raise HTTPException(status_code=500, detail=f"SQL error: {resp.status.error}")

    if resp.manifest and resp.result:
        columns = [col.name for col in resp.manifest.schema.columns]
        rows = []
        if resp.result.data_array:
            for row in resp.result.data_array:
                rows.append(dict(zip(columns, row)))
        return rows
    return []
