"""Databricks Detective Series — App entry point."""
import json
import logging
import threading
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from config import CASE_TABLES, DELTA_LEADERBOARD_TABLE, DELTA_ACTIVITY_TABLE, GLOBAL_LEADERBOARD_URL
from models import validate_player_name
from services.leaderboard import reserve_player_name
from errors import register_error_handlers
from logging_config import setup_logging, RequestTimingMiddleware
from services.sql import execute_sql, get_workspace_client, get_warehouse_id
from services.leaderboard import init_db, ensure_delta_table, restore_from_delta

from routes import cases as cases_router
from routes import query as query_router
from routes import leaderboard as leaderboard_router

# --- Structured logging ---
logger = setup_logging()

# Profanity filter (optional dependency)
try:
    from better_profanity import profanity
    profanity.load_censor_words()
except ImportError:
    logger.warning("better_profanity not installed, profanity filtering disabled")


# --- Initialize SQLite leaderboard ---
init_db()


# --- Startup helpers (run once during lifespan) ---

def _grant_table_access():
    """Grant SELECT on individual case tables to all workspace users."""
    granted = 0
    for table in CASE_TABLES:
        try:
            execute_sql(f"GRANT SELECT ON TABLE {table} TO `account users`")
            granted += 1
        except Exception:
            pass
    if granted:
        logger.info("Granted SELECT on %d case tables to account users", granted)
    try:
        execute_sql("GRANT SELECT ON TABLE workspace.default.player_scores TO `account users`")
    except Exception:
        pass


def _ensure_player_scores_schema(client, wh_id):
    """Ensure player_scores table has the latest schema."""
    needs_recreate = False
    try:
        cols = execute_sql("DESCRIBE player_scores", client, wh_id)
        col_names = [c.get("col_name", c.get("column_name", "")) for c in cols]
        if "solve_time_seconds" not in col_names or "email" not in col_names or "first_try_cases" not in col_names:
            needs_recreate = True
    except Exception:
        needs_recreate = True

    if needs_recreate:
        try:
            execute_sql("DROP TABLE IF EXISTS player_scores", client, wh_id)
        except Exception:
            pass
        execute_sql("""
            CREATE TABLE IF NOT EXISTS player_scores (
                player_id STRING, display_name STRING, email STRING,
                detective_rank STRING, total_score INT, cases_solved INT,
                last_case_completed STRING, solve_time_seconds INT,
                attempts INT, first_try_cases STRING, updated_at TIMESTAMP
            )
        """, client, wh_id)
        logger.info("player_scores table recreated with new schema")


def _load_case_data():
    """Load all case JSON files from the cases/ directory."""
    cases_dir = Path(__file__).parent / "cases"
    loaded = {}
    for case_file in sorted(cases_dir.glob("*.json")):
        with open(case_file) as f:
            data = json.load(f)
            loaded[data["case_id"]] = data
    return loaded


# --- Application Lifespan ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize workspace client and warehouse
    w = get_workspace_client()
    cases = _load_case_data()
    active_case_id = next(iter(cases)) if cases else None
    warehouse_id = get_warehouse_id(w)
    # Per-case Genie spaces are created inside /api/setup once each case's tables
    # exist. Start empty; cases_router populates this dict and mirrors into query_router.
    genie_space_ids: dict[str, str] = {}

    if GLOBAL_LEADERBOARD_URL:
        logger.info("Privacy: player emails are stored locally and submitted to the global leaderboard at %s", GLOBAL_LEADERBOARD_URL)

    if warehouse_id:
        logger.info("SQL warehouse connected")

        try:
            _ensure_player_scores_schema(w, warehouse_id)
        except Exception as e:
            logger.error("Player scores schema update failed: %s", e)

        # Ensure the Delta leaderboard table exists now so writes don't race it.
        # The (potentially slow) row-by-row restore is deferred to the background
        # thread below so the app can start serving immediately.
        try:
            _delta_ready = ensure_delta_table(execute_sql)
        except Exception as e:
            _delta_ready = False
            logger.warning("Delta leaderboard setup failed (non-fatal): %s", e)

        # Migrate Delta leaderboard table: add email column if missing
        try:
            execute_sql(f"ALTER TABLE {DELTA_LEADERBOARD_TABLE} ADD COLUMN email STRING")
        except Exception:
            pass  # Column already exists

        # Create activity log Delta table
        try:
            execute_sql(f"""
                CREATE TABLE IF NOT EXISTS {DELTA_ACTIVITY_TABLE} (
                    player_id STRING, email STRING, action STRING,
                    detail STRING, created_at STRING
                ) USING DELTA
            """)
        except Exception:
            pass

        # Initialize route modules — both share the same dict so cases_router
        # can register per-case spaces and query_router sees them immediately.
        query_router.init(genie_space_ids)
        cases_router.init(cases, active_case_id, warehouse_id, genie_space_ids, w)
        leaderboard_router.init(cases, active_case_id)

        # Move slow, best-effort setup tasks to a background thread so the app
        # starts serving immediately. Genie space creation moved into /api/setup.
        def _background_setup():
            # Warm up the warehouse so the first user query doesn't hit a cold start
            try:
                execute_sql("SELECT 1")
                logger.info("Warehouse warmed up")
            except Exception as e:
                logger.warning("Warehouse warm-up failed: %s", e)
            # Grant table access (30+ GRANT statements, ~5-10s)
            try:
                _grant_table_access()
            except Exception as e:
                logger.error("Table grant failed: %s", e)
            # Restore leaderboard state from Delta — kept off the boot path so
            # first-interactive is fast. Returning players see their scores
            # appear within a few seconds of app start.
            if _delta_ready:
                try:
                    restore_from_delta(execute_sql)
                except Exception as e:
                    logger.warning("Delta restore failed (non-fatal): %s", e)

        threading.Thread(target=_background_setup, daemon=True).start()

        # Warehouse keep-alive: serverless warehouses stop after ~10 min idle.
        # Fire a lightweight query every 8 minutes to prevent mid-session cold starts.
        def _warehouse_keepalive():
            import time as _time
            while True:
                _time.sleep(480)  # 8 minutes
                try:
                    execute_sql("SELECT 1")
                    logger.debug("Warehouse keep-alive ping sent")
                except Exception as e:
                    logger.debug("Warehouse keep-alive failed (may be idle): %s", e)

        threading.Thread(target=_warehouse_keepalive, daemon=True).start()
    else:
        logger.warning("No SQL warehouse found")
        query_router.init(genie_space_ids)
        cases_router.init(cases, active_case_id, warehouse_id, genie_space_ids, w)
        leaderboard_router.init(cases, active_case_id)

    yield

    # Shutdown: close the shared Genie HTTP client.
    try:
        await query_router.shutdown_genie_http()
    except Exception:
        pass


# --- Create App ---

app = FastAPI(title="Databricks Detective Series", lifespan=lifespan)

# Register unified error handlers
register_error_handlers(app)

# Request timing middleware (added before CORS so it wraps all requests)
app.add_middleware(RequestTimingMiddleware, logger=logging.getLogger("detective.http"))

# Security headers middleware
from starlette.middleware.base import BaseHTTPMiddleware as _BaseHTTPMiddleware

class SecurityHeadersMiddleware(_BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self';"
        )
        return response

app.add_middleware(SecurityHeadersMiddleware)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

# Include route modules
app.include_router(cases_router.router)
app.include_router(query_router.router)
app.include_router(leaderboard_router.router)


# --- Simple endpoints that don't need a separate module ---

@app.get("/api/health")
async def health():
    """Enriched health check — reports component status without exposing internals."""
    from services.leaderboard import get_db

    checks = {"status": "ok", "warehouse": False, "genie": False, "database": False, "scores_count": 0}

    # Check warehouse connectivity
    try:
        wh_id = get_warehouse_id()
        checks["warehouse"] = wh_id is not None
    except Exception:
        pass

    # Check Genie availability — any per-case space registered counts as "up"
    checks["genie"] = bool(cases_router._genie_space_ids)

    # Check SQLite database
    try:
        with get_db() as db:
            checks["database"] = True
            row = db.execute("SELECT COUNT(*) as cnt FROM scores").fetchone()
            checks["scores_count"] = row["cnt"] if row else 0
    except Exception:
        pass

    checks["cases_loaded"] = len(cases_router._cases)

    if not checks["warehouse"]:
        checks["status"] = "degraded"

    return checks


@app.get("/api/me")
async def get_current_user(request: Request):
    """Return the authenticated user's identity and reserved name if any."""
    from services.leaderboard import get_db
    email = request.headers.get("X-Forwarded-Email", "")
    reserved_name = None
    solved_cases = {}
    if email:
        with get_db() as db:
            row = db.execute("SELECT name FROM player_names WHERE player_id = ?", (email,)).fetchone()
            if row:
                reserved_name = row["name"]
            # Fetch previously solved cases
            scores = db.execute(
                "SELECT case_id, first_try FROM scores WHERE player_id = ?", (email,)
            ).fetchall()
            for s in scores:
                solved_cases[s["case_id"]] = {"firstTry": bool(s["first_try"])}
    return {"email": email, "player_id": email or "", "reserved_name": reserved_name, "solved_cases": solved_cases}


@app.post("/api/validate-name")
async def validate_name_endpoint(request: Request, body: dict):
    """Validate a player name and reserve it — checks global leaderboard first to prevent cross-deployment duplicates."""
    from services.global_leaderboard import register_player_globally, check_name_globally
    from config import DEPLOYMENT_ID

    name = body.get("name", "")
    player_id = request.headers.get("X-Forwarded-Email", "") or body.get("player_id", "")
    try:
        validated = validate_player_name(name)
    except ValueError as e:
        return {"valid": False, "error": str(e)}

    if not player_id:
        return {"valid": True, "name": validated}

    # Short-circuit: if this player already owns exactly this name locally, skip all
    # global checks — Railway would return "available: false" for their own name.
    from services.leaderboard import get_db
    with get_db() as db:
        already_mine = db.execute(
            "SELECT name FROM player_names WHERE player_id = ? AND name = ? COLLATE NOCASE",
            (player_id, validated)
        ).fetchone()
        if already_mine:
            return {"valid": True, "name": already_mine["name"]}

    # Cross-deployment collision check: verify the name isn't claimed by any other
    # email on any deployment before attempting registration.
    # Railway returns {"available": false, "suggested": "..."} when taken.
    # check-name is a public read endpoint on Railway, so no token needed.
    if GLOBAL_LEADERBOARD_URL:
        global_check = check_name_globally(validated)
        if global_check and not global_check.get("available", True):
            suggested = global_check.get("suggested", f"{validated}-2")
            return {"valid": False, "suggested": suggested,
                    "error": f"'{validated}' is already taken globally — how about '{suggested}'?"}

    # Attempt registration with the global leaderboard
    global_result = register_player_globally(validated, DEPLOYMENT_ID)
    if global_result:
        if global_result.get("status") == "existing":
            # This email is already registered globally — their name is locked.
            # Always return the globally registered name regardless of what they typed.
            # The /api/me endpoint pre-populates the correct name so this is rarely hit.
            global_name = global_result["username"]
            reserve_player_name(global_name, player_id)
            return {"valid": True, "name": global_name}
        elif global_result.get("status") == "created":
            # Successfully reserved globally — also reserve locally
            reserve_player_name(validated, player_id)
            return {"valid": True, "name": validated}
        elif global_result.get("status") == "taken":
            suggested = global_result.get("suggested", f"{validated}-2")
            return {"valid": False, "suggested": suggested,
                    "error": f"'{validated}' is already taken — how about '{suggested}'?"}

    # Fallback to local-only if global API is unavailable
    result = reserve_player_name(validated, player_id)
    if result["available"]:
        return {"valid": True, "name": result["name"]}
    else:
        return {"valid": False, "suggested": result["suggested"],
                "error": f"'{validated}' is already taken — how about '{result['suggested']}'?"}


@app.get("/booth")
async def serve_booth():
    """Serve the live booth display page."""
    booth_path = Path("frontend_dist/booth.html")
    if booth_path.exists():
        return FileResponse(booth_path)
    return {"error": "Booth display not found"}


# --- Serve Frontend (must be last — catches all paths) ---
frontend_dir = Path(__file__).parent / "frontend_dist"
if (frontend_dir / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=frontend_dir / "assets"), name="assets")
    if (frontend_dir / "images").is_dir():
        app.mount("/images", StaticFiles(directory=frontend_dir / "images"), name="images")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = frontend_dir / full_path
        # Prevent path traversal: resolved path must stay within frontend_dist
        try:
            if full_path and file_path.resolve().is_relative_to(frontend_dir.resolve()) \
                    and file_path.exists() and file_path.is_file():
                return FileResponse(file_path)
        except (ValueError, OSError):
            pass
        return FileResponse(frontend_dir / "index.html")
