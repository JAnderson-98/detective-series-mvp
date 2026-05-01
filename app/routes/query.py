"""SQL query and Genie AI routes."""
import asyncio
import logging
import re
import httpx
from fastapi import APIRouter, Request, HTTPException

from models import QueryRequest, GenieRequest
from services.sql import execute_sql, get_workspace_client
from services.genie import get_genie_token
from services.leaderboard import check_rate_limit, log_activity, save_activity_to_delta
from config import CASE_TABLES, ALLOWED_TABLE_NAMES, BLOCKED_QUERY_PATTERNS

# Reused across /api/genie requests so connections + TLS handshakes are amortised.
# Closed on app shutdown via shutdown_genie_http().
_genie_http: httpx.AsyncClient | None = None


def _get_genie_http() -> httpx.AsyncClient:
    global _genie_http
    if _genie_http is None:
        _genie_http = httpx.AsyncClient(timeout=60.0)
    return _genie_http


async def shutdown_genie_http():
    global _genie_http
    if _genie_http is not None:
        await _genie_http.aclose()
        _genie_http = None

logger = logging.getLogger("detective.query")

router = APIRouter()

_genie_space_ids: dict[str, str] = {}

def init(genie_space_ids: dict[str, str]):
    global _genie_space_ids
    _genie_space_ids = genie_space_ids


def register_genie_space(case_id: str, space_id: str):
    """Register a newly-created per-case Genie space."""
    _genie_space_ids[case_id] = space_id


# --- Query sanitization ---

# Matches line comments: -- to end of line
_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
# Matches any whitespace sequence (including unusual unicode whitespace)
_WHITESPACE_RE = re.compile(r"\s+")


def _strip_block_comments(sql: str) -> str:
    """Remove /* ... */ block comments using a stateful parser.

    Handles nested comments (e.g. /*/* inner */ outer */) correctly.
    A regex non-greedy substitution cannot handle nesting and can allow
    injected SQL to pass through after partial stripping.
    """
    result = []
    depth = 0
    i = 0
    n = len(sql)
    while i < n:
        if i + 1 < n and sql[i] == "/" and sql[i + 1] == "*":
            depth += 1
            i += 2
        elif i + 1 < n and sql[i] == "*" and sql[i + 1] == "/" and depth > 0:
            depth -= 1
            i += 2
            if depth == 0:
                result.append(" ")
        elif depth == 0:
            result.append(sql[i])
            i += 1
        else:
            i += 1
    return "".join(result)


def _sanitize_sql(raw: str) -> str:
    """Strip comments, normalize whitespace, and validate for injection patterns.

    Returns the sanitized SQL string or raises HTTPException on violations.
    """
    sql = raw.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="Empty query, detective.")

    # 1. Block semicolons — prevent statement stacking
    if ";" in sql:
        raise HTTPException(
            status_code=400,
            detail="Multiple statements are not allowed, detective. One query at a time.",
        )

    # 2. Strip SQL comments so they can't hide malicious keywords
    cleaned = _strip_block_comments(sql)
    cleaned = _LINE_COMMENT_RE.sub(" ", cleaned)

    # 3. Normalize whitespace (collapses tabs, newlines, unusual chars to single space)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()

    if not cleaned:
        raise HTTPException(status_code=400, detail="Empty query after removing comments, detective.")

    # 4. Statement type check on the cleaned SQL
    first_word = cleaned.upper().split()[0]
    if first_word not in ("SELECT", "SHOW", "DESCRIBE", "DESC", "WITH"):
        raise HTTPException(
            status_code=400,
            detail="Only SELECT, WITH, SHOW, and DESCRIBE queries are allowed, detective.",
        )

    # 5. Restrict SHOW to safe forms that don't leak workspace metadata.
    #    Allow: SHOW TABLES, SHOW COLUMNS, SHOW CREATE TABLE.
    #    Block: SHOW SCHEMAS, SHOW CATALOGS, SHOW GRANTS, SHOW DATABASES, etc.
    if first_word == "SHOW":
        second_word = cleaned.upper().split()[1] if len(cleaned.split()) > 1 else ""
        if second_word not in ("TABLES", "COLUMNS", "CREATE"):
            raise HTTPException(
                status_code=400,
                detail="Only SHOW TABLES, SHOW COLUMNS, and SHOW CREATE TABLE are permitted, detective.",
            )

    # 5. Blocked pattern check on cleaned lowercase
    cleaned_lower = cleaned.lower()
    for blocked in BLOCKED_QUERY_PATTERNS:
        if blocked in cleaned_lower:
            raise HTTPException(
                status_code=400,
                detail="Access to system tables is restricted, detective. Stick to the case evidence.",
            )

    return cleaned  # Execute the cleaned version to prevent TOCTOU bypass via comments


# --- Friendly error mapping ---
_ERROR_PATTERNS = [
    ("TABLE_OR_VIEW_NOT_FOUND", "Table not found, detective. Check the Evidence Room for available tables."),
    ("COLUMN_NOT_FOUND", "Column not found. Hover over a table in the Evidence Room to see its columns."),
    ("UNRESOLVED_COLUMN", "Unknown column name. Hover over a table in the Evidence Room to check the column names."),
    ("PARSE_SYNTAX_ERROR", "SQL syntax error. Double-check your query — maybe a missing comma, quote, or keyword?"),
    ("MISSING_COLUMN", "A column in your query doesn't exist. Check the table schema in the Evidence Room."),
    ("AMBIGUOUS_REFERENCE", "Ambiguous column name — try using table_name.column_name to be specific."),
    ("GROUP_BY", "GROUP BY error. Every non-aggregated column in SELECT must appear in GROUP BY."),
    ("MISSING_AGGREGATION", "Missing aggregation — when using GROUP BY, non-grouped columns need an aggregate function (COUNT, SUM, etc)."),
    ("DIVIDE_BY_ZERO", "Division by zero in your query. Add a CASE WHEN to handle zero values."),
    ("timeout", "The SQL warehouse is waking up. Please try again in a moment."),
    ("warehouse", "The SQL warehouse is temporarily unavailable. Try again shortly."),
]


def _friendly_error(raw: str) -> str:
    """Map raw Databricks SQL errors to detective-themed messages."""
    upper = raw.upper()
    for pattern, friendly in _ERROR_PATTERNS:
        if pattern.upper() in upper:
            return friendly
    # Fallback: log the raw error, return a generic message
    logger.warning("Unmatched SQL error: %s", raw[:500])
    return "Query error, detective. Check your syntax and try again."


@router.post("/api/query")
async def run_query(req: QueryRequest, request: Request):
    """Execute a SQL query against the case data."""
    # Rate limit: 10 queries per 30 seconds per user
    rate_key = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or (request.client.host if request.client else "unknown")
    )
    if not check_rate_limit(f"query:{rate_key}", window=30, max_hits=10):
        raise HTTPException(status_code=429, detail="Slow down, detective! Too many queries. Wait a moment.")

    sql = _sanitize_sql(req.sql)

    user_email = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or request.headers.get("X-Forwarded-Preferred-Username")
        or "unknown"
    )

    try:
        results = execute_sql(sql)
        # Log query activity — metadata only, no raw SQL (may contain sensitive string literals)
        try:
            tables_mentioned = [t for t in ALLOWED_TABLE_NAMES if t in sql.lower()]
            meta = {"query_length": len(sql), "tables": tables_mentioned}
            created_at = log_activity(None, user_email, "query", meta)
            save_activity_to_delta(execute_sql, None, user_email, "query", meta, created_at)
        except Exception:
            pass
        return {"columns": list(results[0].keys()) if results else [], "rows": results}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=_friendly_error(str(e)))



@router.post("/api/genie")
async def ask_genie(req: GenieRequest, request: Request):
    """Use the real Databricks Genie API to investigate case data."""
    # Rate limit: 5 Genie requests per 60 seconds per user (most expensive endpoint)
    rate_key = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or (request.client.host if request.client else "unknown")
    )
    if not check_rate_limit(f"genie:{rate_key}", window=60, max_hits=5):
        raise HTTPException(status_code=429, detail="Genie needs a moment to rest. Try again shortly.")
    user_email = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or request.headers.get("X-Forwarded-Preferred-Username")
        or "unknown"
    )
    if not req.case_id:
        return {"error": "missing_case_id", "response": "Genie needs a case context — please reopen the case and try again."}

    space_id = _genie_space_ids.get(req.case_id)
    if not space_id:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "genie_warming_up",
                "response": "Genie's still reading up on this case — give it about 30 seconds and try again.",
            },
        )

    w = get_workspace_client()
    host = w.config.host.rstrip("/")
    token = get_genie_token(w)
    if not token:
        return {"error": "No Genie token available", "response": "Genie is not available right now."}
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    try:
        client = _get_genie_http()
        # Start new conversation or continue existing one
        if req.conversation_id:
            resp = await client.post(
                f"{host}/api/2.0/genie/spaces/{space_id}/conversations/{req.conversation_id}/messages",
                headers=headers,
                json={"content": req.question},
            )
        else:
            resp = await client.post(
                f"{host}/api/2.0/genie/spaces/{space_id}/start-conversation",
                headers=headers,
                json={"content": req.question},
            )

        resp.raise_for_status()
        data = resp.json()

        conversation_id = data.get("conversation_id") or data.get("conversation", {}).get("conversation_id")
        message_id = data.get("message_id") or data.get("message", {}).get("message_id")

        # Poll for completion — start tight, back off to 2s. Same total
        # max-wait (~60s), but fast answers return without a 2s floor.
        delay = 0.3
        for _ in range(30):
            msg_resp = await client.get(
                f"{host}/api/2.0/genie/spaces/{space_id}/conversations/{conversation_id}/messages/{message_id}",
                headers=headers,
            )
            msg_data = msg_resp.json()
            status = msg_data.get("status", "")

            if status in ("COMPLETED", "FAILED"):
                break
            await asyncio.sleep(delay)
            delay = min(delay * 1.5, 2.0)

        # Parse attachments
        result = {
            "conversation_id": conversation_id,
            "message_id": message_id,
            "status": msg_data.get("status"),
            "text": None,
            "query": None,
            "query_description": None,
            "query_result": None,
            "suggested_questions": None,
            "error": None,
        }

        if msg_data.get("error"):
            result["error"] = msg_data["error"].get("error", "Unknown error")

        for attachment in msg_data.get("attachments", []):
            if "text" in attachment:
                result["text"] = attachment["text"].get("content", "")
            elif "query" in attachment:
                q = attachment["query"]
                result["query"] = q.get("query")
                result["query_description"] = q.get("description")
                # Fetch query results
                attachment_id = attachment.get("attachment_id")
                if attachment_id and q.get("query_result_metadata", {}).get("row_count", 0) > 0:
                    try:
                        qr_resp = await client.get(
                            f"{host}/api/2.0/genie/spaces/{space_id}/conversations/{conversation_id}/messages/{message_id}/query-result/{attachment_id}",
                            headers=headers,
                        )
                        qr_data = qr_resp.json()
                        sr = qr_data.get("statement_response", {})
                        columns = [c["name"] for c in sr.get("manifest", {}).get("schema", {}).get("columns", [])]
                        rows = []
                        for row in sr.get("result", {}).get("data_array", []):
                            rows.append(dict(zip(columns, row)))
                        result["query_result"] = {"columns": columns, "rows": rows}
                    except Exception as e:
                        logger.warning("Error fetching Genie query result: %s", e)
            elif "suggested_questions" in attachment:
                result["suggested_questions"] = attachment["suggested_questions"].get("questions", [])

        # Log Genie activity
        try:
            created_at = log_activity(None, user_email, "genie", {"question": req.question})
            save_activity_to_delta(execute_sql, None, user_email, "genie", {"question": req.question}, created_at)
        except Exception:
            pass

        return result

    except Exception as e:
        logger.warning("Genie error: %s", e)
        return {
            "error": "genie_error",
            "text": "Genie is having trouble right now. Try asking again in a moment.",
        }


@router.get("/api/tables")
async def list_tables():
    """List available investigation tables."""
    try:
        rows = execute_sql("SHOW TABLES")
        tables = [
            r.get("tableName", r.get("table_name", ""))
            for r in rows
            if r.get("tableName", r.get("table_name", ""))
            not in ("player_scores",)
        ]
        return {"tables": tables}
    except Exception as e:
        logger.warning("Table list error: %s", e)
        return {"tables": [], "error": "Failed to load tables"}


@router.get("/api/tables/{table_name}/schema")
async def get_table_schema(table_name: str):
    """Describe a table's schema."""
    allowed = [
        # Case 001
        "lakeview_residents",
        "scooter_licenses",
        "event_checkins",
        "financial_transactions",
        "witness_interviews",
        "challenge_reports",
        # Case 002
        "merchants",
        "customers",
        "accounts",
        "transactions",
        "device_logins",
        "fraud_alerts",
        # Case 003
        "patients",
        "symptom_reports",
        "food_vendors",
        "event_attendance",
        "vendor_health_inspections",
        # Case 004
        "suppliers",
        "products",
        "purchase_orders",
        "delivery_receipts",
        "inventory_snapshots",
        "customer_reviews",
        # Case 005
        "component_suppliers",
        "components",
        "batches",
        "component_usage",
        "production_runs",
        "defect_reports",
    ]
    if table_name not in allowed:
        raise HTTPException(status_code=404, detail="Table not found in this case")
    try:
        return _fetch_table_schema(table_name)
    except HTTPException:
        raise
    except Exception as e:
        logger.warning("Schema describe error for %s: %s", table_name, e)
        raise HTTPException(status_code=500, detail="Failed to load table schema")


# Schema is immutable for the life of this process — cache the DESCRIBE round-trip.
_schema_cache: dict[str, dict] = {}


def _fetch_table_schema(table_name: str) -> dict:
    cached = _schema_cache.get(table_name)
    if cached is not None:
        return cached
    rows = execute_sql(f"DESCRIBE {table_name}")
    result = {"table": table_name, "columns": rows}
    _schema_cache[table_name] = result
    return result
