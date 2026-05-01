import os

# --- Genie Config ---
GENIE_API_TOKEN = os.environ.get("GENIE_API_TOKEN", "")

# --- Global Leaderboard ---
GLOBAL_LEADERBOARD_URL = os.environ.get("GLOBAL_LEADERBOARD_URL", "")

# --- Databricks workspace host (used in X-Workspace-Host on Railway calls) ---
# The Apps platform sets DATABRICKS_HOST automatically. Falls back to the SDK
# config for local development (e.g. running outside Databricks Apps).
DATABRICKS_HOST = os.environ.get("DATABRICKS_HOST", "")
if not DATABRICKS_HOST:
    try:
        from databricks.sdk import WorkspaceClient
        DATABRICKS_HOST = (WorkspaceClient().config.host or "").rstrip("/")
    except Exception:
        DATABRICKS_HOST = ""

def _resolve_workspace_id() -> str:
    """Resolve workspace ID for use as the external deployment identifier.
    Priority: DEPLOYMENT_ID env var (named-event override) → DATABRICKS_WORKSPACE_ID
    env var → Databricks SDK config → Azure URL parse → empty string."""
    if v := os.environ.get("DEPLOYMENT_ID", ""):
        return v
    if v := os.environ.get("DATABRICKS_WORKSPACE_ID", ""):
        return v
    try:
        import concurrent.futures as _cf
        def _sdk_id():
            from databricks.sdk import WorkspaceClient
            w = WorkspaceClient()
            ws_id = getattr(w.config, "workspace_id", None)
            if ws_id:
                return str(ws_id)
            import re
            m = re.search(r"adb-(\d+)", w.config.host or "")
            return m.group(1) if m else ""
        with _cf.ThreadPoolExecutor(max_workers=1) as ex:
            result = ex.submit(_sdk_id).result(timeout=5)
            if result:
                return result
    except Exception:
        pass
    return ""

DEPLOYMENT_ID = _resolve_workspace_id()

# SQLite DB is ephemeral (Databricks Apps don't expose a persistent filesystem).
# Durable state lives in Delta tables; SQLite is only a local cache rebuilt on
# each startup from Delta.
LEADERBOARD_DB = os.environ.get("LEADERBOARD_DB", "leaderboard.db")

VALID_CASE_IDS = {"spark-001", "impostor-002", "lurgy-003", "short-004", "defective-005"}

# --- Scoring ---
MAX_SCORE = 1000
MIN_SCORE = 100
WRONG_GUESS_PENALTY = 150
HINT_PENALTY = 50


def compute_score(solve_time_seconds: int, wrong_guesses: int, hints_used: int) -> int:
    """Canonical score computation. Used by solve endpoints and global leaderboard validation."""
    return max(MIN_SCORE, MAX_SCORE - solve_time_seconds - (wrong_guesses * WRONG_GUESS_PENALTY) - (hints_used * HINT_PENALTY))


# --- Database Config ---
CATALOG = "workspace"
SCHEMA = "default"
DELTA_LEADERBOARD_TABLE = "workspace.default.detective_leaderboard"
DELTA_ACTIVITY_TABLE = "workspace.default.detective_activity_log"

# --- Case Tables ---
# Per-case mapping so each case gets its own scoped Genie space (and so GRANTs /
# data generation can iterate case-by-case).
CASE_TABLE_MAP = {
    "spark-001": [
        "workspace.default.lakeview_residents",
        "workspace.default.scooter_licenses",
        "workspace.default.event_checkins",
        "workspace.default.financial_transactions",
        "workspace.default.witness_interviews",
        "workspace.default.challenge_reports",
    ],
    "impostor-002": [
        "workspace.default.merchants",
        "workspace.default.customers",
        "workspace.default.accounts",
        "workspace.default.transactions",
        "workspace.default.device_logins",
        "workspace.default.fraud_alerts",
    ],
    "lurgy-003": [
        "workspace.default.patients",
        "workspace.default.symptom_reports",
        "workspace.default.food_vendors",
        "workspace.default.event_attendance",
        "workspace.default.vendor_health_inspections",
    ],
    "short-004": [
        "workspace.default.suppliers",
        "workspace.default.products",
        "workspace.default.purchase_orders",
        "workspace.default.delivery_receipts",
        "workspace.default.inventory_snapshots",
        "workspace.default.customer_reviews",
    ],
    "defective-005": [
        "workspace.default.component_suppliers",
        "workspace.default.components",
        "workspace.default.batches",
        "workspace.default.component_usage",
        "workspace.default.production_runs",
        "workspace.default.defect_reports",
    ],
}

# Flat list of every case table — still used by startup GRANTs and by query
# sanitization. Derived from CASE_TABLE_MAP so the two stay in sync.
CASE_TABLES = [t for tables in CASE_TABLE_MAP.values() for t in tables]

# Allowed table names for query validation (short names only)
ALLOWED_TABLE_NAMES = {t.split(".")[-1].lower() for t in CASE_TABLES}
ALLOWED_TABLE_NAMES.add("player_scores")

BLOCKED_QUERY_PATTERNS = ["information_schema", "system.", "detective_leaderboard", "detective_activity_log"]

# --- Admin Allowlist ---
# Set ADMIN_EMAILS (comma-separated) in app.yaml env to grant admin access.
# If not set, admin endpoints are disabled entirely.
_admin_raw = os.environ.get("ADMIN_EMAILS", "")
ADMIN_EMAILS = {e.strip().lower() for e in _admin_raw.split(",") if e.strip()}
