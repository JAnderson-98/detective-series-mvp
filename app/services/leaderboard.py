"""Leaderboard persistence — SQLite + Delta table."""
import logging
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone

from config import (
    LEADERBOARD_DB,
    DELTA_LEADERBOARD_TABLE, DELTA_ACTIVITY_TABLE,
)

logger = logging.getLogger("detective.leaderboard")


# --- Rate Limiting ---
_rate_limits = {}


def check_rate_limit(key: str, window: int = 10, max_hits: int = 2) -> bool:
    # NOTE: Rate limit state is in-memory and resets on every app restart.
    # This is acceptable for single-instance event deployments. For high-traffic
    # or multi-instance deployments, replace with a Redis-backed implementation.
    now = time.time()
    if key in _rate_limits:
        count, start = _rate_limits[key]
        if now - start < window:
            if count >= max_hits:
                return False
            _rate_limits[key] = (count + 1, start)
        else:
            _rate_limits[key] = (1, now)
    else:
        _rate_limits[key] = (1, now)
    return True


# --- SQLite ---

def init_db():
    """Initialize the leaderboard SQLite database."""
    logger.info("Leaderboard DB: %s", LEADERBOARD_DB)
    conn = sqlite3.connect(LEADERBOARD_DB)
    # WAL mode allows concurrent readers + single writer without blocking
    conn.execute("PRAGMA journal_mode=WAL")
    # Wait up to 5s if another connection holds a write lock
    conn.execute("PRAGMA busy_timeout=5000")
    cursor = conn.execute("PRAGMA table_info(scores)")
    existing_cols = {row[1] for row in cursor.fetchall()}
    if not existing_cols:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id TEXT NOT NULL,
                player_name TEXT NOT NULL,
                case_id TEXT NOT NULL,
                score INTEGER NOT NULL,
                solve_time_seconds INTEGER DEFAULT 0,
                attempts INTEGER DEFAULT 1,
                first_try INTEGER DEFAULT 0,
                submitted_at TEXT NOT NULL,
                email TEXT,
                UNIQUE(player_id, case_id)
            )
        """)
    elif "player_id" not in existing_cols:
        conn.execute("ALTER TABLE scores ADD COLUMN player_id TEXT DEFAULT ''")
        conn.execute("UPDATE scores SET player_id = player_name WHERE player_id = ''")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scores_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id TEXT NOT NULL,
                player_name TEXT NOT NULL,
                case_id TEXT NOT NULL,
                score INTEGER NOT NULL,
                solve_time_seconds INTEGER DEFAULT 0,
                attempts INTEGER DEFAULT 1,
                first_try INTEGER DEFAULT 0,
                submitted_at TEXT NOT NULL,
                email TEXT,
                UNIQUE(player_id, case_id)
            )
        """)
        conn.execute("""
            INSERT OR IGNORE INTO scores_new
            (player_id, player_name, case_id, score, solve_time_seconds, attempts, first_try, submitted_at, email)
            SELECT player_id, player_name, case_id, score, solve_time_seconds, attempts, first_try, submitted_at,
                   COALESCE(ip_address, NULL)
            FROM scores
        """)
        conn.execute("DROP TABLE scores")
        conn.execute("ALTER TABLE scores_new RENAME TO scores")
    else:
        # Migration: rename ip_address to email if needed
        if "ip_address" in existing_cols and "email" not in existing_cols:
            conn.execute("ALTER TABLE scores ADD COLUMN email TEXT")
            conn.execute("UPDATE scores SET email = ip_address")
            logger.info("Migrated ip_address data to email column")
        elif "email" not in existing_cols:
            conn.execute("ALTER TABLE scores ADD COLUMN email TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_scores_player_id ON scores(player_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_scores_player_name ON scores(player_name)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS hints_used (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id TEXT NOT NULL,
            case_id TEXT NOT NULL,
            step_id INTEGER NOT NULL,
            used_at TEXT NOT NULL,
            UNIQUE(player_id, case_id, step_id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id TEXT,
            email TEXT,
            action TEXT NOT NULL,
            detail TEXT,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS player_names (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            player_id TEXT NOT NULL UNIQUE,
            reserved_at TEXT NOT NULL
        )
    """)

    # Migrate: ensure player_id has a UNIQUE constraint (older tables may lack it)
    # SQLite can't ALTER to add constraints, so recreate if needed
    cursor = conn.execute("PRAGMA table_info(player_names)")
    cols = {row[1]: row for row in cursor.fetchall()}
    if cols:
        # Check if UNIQUE index on player_id exists
        indexes = conn.execute("PRAGMA index_list(player_names)").fetchall()
        has_pid_unique = False
        for idx in indexes:
            idx_info = conn.execute(f"PRAGMA index_info({idx[1]})").fetchall()
            if len(idx_info) == 1 and idx_info[0][2] == "player_id":
                has_pid_unique = True
                break
        if not has_pid_unique:
            try:
                conn.execute("CREATE UNIQUE INDEX idx_player_names_pid ON player_names(player_id)")
            except sqlite3.IntegrityError:
                # Duplicates exist — keep the earliest reservation per player_id
                conn.execute("""
                    DELETE FROM player_names WHERE id NOT IN (
                        SELECT MIN(id) FROM player_names GROUP BY player_id
                    )
                """)
                conn.execute("CREATE UNIQUE INDEX idx_player_names_pid ON player_names(player_id)")

    conn.commit()
    conn.close()


@contextmanager
def get_db():
    conn = sqlite3.connect(LEADERBOARD_DB)
    conn.execute("PRAGMA busy_timeout=5000")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def reserve_player_name(name: str, player_id: str) -> dict:
    """
    Reserve a unique player name. If the name is taken, suggest name-2, name-3, etc.
    Names are locked once reserved — a player's existing name is always returned.
    Returns {"available": True, "name": name} or {"available": False, "suggested": "name-2"}.
    """
    with get_db() as db:
        # If this player already has a name, return it — names are locked once reserved.
        existing = db.execute(
            "SELECT name FROM player_names WHERE player_id = ?", (player_id,)
        ).fetchone()
        if existing:
            return {"available": True, "name": existing["name"]}

        # Try to reserve the exact name
        try:
            now = datetime.now(timezone.utc).isoformat()
            db.execute(
                "INSERT INTO player_names (name, player_id, reserved_at) VALUES (?, ?, ?)",
                (name, player_id, now)
            )
            return {"available": True, "name": name}
        except sqlite3.IntegrityError:
            pass

        # Name taken — find next available suffix
        rows = db.execute(
            "SELECT name FROM player_names WHERE name = ? COLLATE NOCASE OR name LIKE ? COLLATE NOCASE",
            (name, f"{name}-%")
        ).fetchall()
        taken = {r["name"].lower() for r in rows}

        suffix = 2
        while f"{name}-{suffix}".lower() in taken:
            suffix += 1
        suggested = f"{name}-{suffix}"
        return {"available": False, "suggested": suggested}


# --- Delta Table Persistence ---

def ensure_delta_table(execute_sql_fn) -> bool:
    """Check Delta leaderboard table exists."""
    try:
        execute_sql_fn(f"SELECT COUNT(*) as cnt FROM {DELTA_LEADERBOARD_TABLE}")
        logger.info("Delta leaderboard table accessible")
        return True
    except Exception:
        try:
            execute_sql_fn(f"""
                CREATE TABLE IF NOT EXISTS {DELTA_LEADERBOARD_TABLE} (
                    player_id STRING, player_name STRING, case_id STRING,
                    score INT, solve_time_seconds INT, attempts INT,
                    first_try INT, submitted_at STRING
                ) USING DELTA
            """)
            logger.info("Delta leaderboard table created")
            return True
        except Exception as e:
            logger.warning("Delta leaderboard unavailable: %s", e)
            return False


def save_score_to_delta(execute_sql_fn, player_id, player_name, case_id, score,
                        solve_time, attempts, first_try, submitted_at, email=""):
    """Best-effort write score to Delta table for persistence."""
    try:
        execute_sql_fn(
            f"""
            MERGE INTO {DELTA_LEADERBOARD_TABLE} t
            USING (SELECT
                :player_id as player_id, :player_name as player_name,
                :case_id as case_id, CAST(:score AS INT) as score,
                CAST(:solve_time AS INT) as solve_time_seconds,
                CAST(:attempts AS INT) as attempts,
                CAST(:first_try AS INT) as first_try,
                :submitted_at as submitted_at,
                :email as email
            ) s
            ON t.player_id = s.player_id AND t.case_id = s.case_id
            WHEN MATCHED AND s.score > t.score THEN UPDATE SET *
            WHEN NOT MATCHED THEN INSERT *
            """,
            parameters={
                "player_id": player_id, "player_name": player_name,
                "case_id": case_id, "score": score, "solve_time": solve_time,
                "attempts": attempts, "first_try": first_try,
                "submitted_at": submitted_at, "email": email,
            }
        )
    except Exception as e:
        logger.warning("Delta save failed: %s", e)


def restore_from_delta(execute_sql_fn):
    """On startup, restore scores and player name reservations from Delta table into SQLite."""
    try:
        rows = execute_sql_fn(f"SELECT * FROM {DELTA_LEADERBOARD_TABLE}")
        if not rows:
            return
        restored = 0
        names_restored = 0
        with get_db() as db:
            for row in rows:
                # Restore scores
                existing = db.execute(
                    "SELECT score FROM scores WHERE player_id = ? AND case_id = ?",
                    (row["player_id"], row["case_id"])
                ).fetchone()
                if existing:
                    if int(row["score"]) > existing["score"]:
                        db.execute("""
                            UPDATE scores SET score = ?, solve_time_seconds = ?, attempts = ?,
                            first_try = ?, submitted_at = ?, player_name = ?
                            WHERE player_id = ? AND case_id = ?
                        """, (int(row["score"]), int(row.get("solve_time_seconds", 0)),
                              int(row.get("attempts", 1)), int(row.get("first_try", 0)),
                              row.get("submitted_at", ""), row["player_name"],
                              row["player_id"], row["case_id"]))
                        restored += 1
                else:
                    db.execute("""
                        INSERT INTO scores (player_id, player_name, case_id, score, solve_time_seconds,
                        attempts, first_try, submitted_at, email)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (row["player_id"], row["player_name"], row["case_id"],
                          int(row["score"]), int(row.get("solve_time_seconds", 0)),
                          int(row.get("attempts", 1)), int(row.get("first_try", 0)),
                          row.get("submitted_at", ""), row.get("email", "")))
                    restored += 1

                # Restore player name reservations — use email as canonical ID,
                # falling back to player_id only if it looks like an email
                pid = row.get("email") or row.get("player_id", "")
                pname = row.get("player_name", "")
                if pname and pid and "@" in pid:
                    try:
                        db.execute(
                            "INSERT OR IGNORE INTO player_names (name, player_id, reserved_at) VALUES (?, ?, ?)",
                            (pname, pid, row.get("submitted_at", ""))
                        )
                        names_restored += 1
                    except Exception:
                        pass

        if restored:
            logger.info("Restored %d scores from Delta table", restored)
        if names_restored:
            logger.info("Restored %d player name reservations from Delta table", names_restored)
    except Exception as e:
        logger.warning("Delta restore failed: %s", e)


def save_score(case_id, score, solve_time, attempts, player_name, player_id,
               user_email, first_try, execute_sql_fn=None):
    """Save score to SQLite (sync), then Delta + Railway in background.

    Railway authentication uses the app's service principal credentials
    (resolved via the Databricks SDK from platform-injected env vars). No
    request-level token plumbing required.
    """
    import threading
    now = datetime.now(timezone.utc).isoformat()
    ft = 1 if first_try else 0
    # Use email as the canonical player ID — it's stable and deduplicated across sessions
    pid = user_email or player_id or player_name

    # SQLite write — synchronous (fast, <5ms). Retry up to 3× on lock contention.
    for _attempt in range(3):
        try:
            with get_db() as db:
                existing = db.execute(
                    "SELECT score FROM scores WHERE player_id = ? AND case_id = ?",
                    (pid, case_id)
                ).fetchone()
                if existing:
                    if score > existing["score"]:
                        db.execute("""
                            UPDATE scores SET score = ?, solve_time_seconds = ?, attempts = ?,
                            first_try = ?, submitted_at = ?, email = ?, player_name = ?
                            WHERE player_id = ? AND case_id = ?
                        """, (score, solve_time, attempts, ft, now, user_email,
                              player_name, pid, case_id))
                else:
                    db.execute("""
                        INSERT INTO scores (player_id, player_name, case_id, score, solve_time_seconds,
                        attempts, first_try, submitted_at, email)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (pid, player_name, case_id, score, solve_time, attempts, ft, now, user_email))
            break  # success
        except sqlite3.OperationalError as e:
            if _attempt < 2 and "locked" in str(e):
                import time as _time
                _time.sleep(0.1 * (_attempt + 1))
                continue
            logger.error("SQLite save failed after retries: %s", e)
        except Exception as e:
            logger.error("SQLite save failed: %s", e)
            break

    # Delta + Railway writes — background thread (don't block the player)
    def _background_sync():
        if execute_sql_fn:
            save_score_to_delta(execute_sql_fn, pid, player_name, case_id, score,
                                solve_time, attempts, ft, now, email=user_email)
        try:
            from services.global_leaderboard import submit_score_globally
            hints_count = 0
            try:
                with get_db() as db:
                    row = db.execute(
                        "SELECT COUNT(*) as cnt FROM hints_used WHERE player_id = ? AND case_id = ?",
                        (pid, case_id)
                    ).fetchone()
                    hints_count = row["cnt"] if row else 0
            except Exception:
                pass
            submit_score_globally(player_name, case_id, score, solve_time,
                                  attempts, first_try, hints_count)
        except Exception as e:
            logger.warning("Global leaderboard sync failed: %s", e)

    threading.Thread(target=_background_sync, daemon=True).start()


# --- Activity Logging ---

def log_activity(player_id, email, action, detail=None):
    """Log an activity to the SQLite activity_log table."""
    import json
    now = datetime.now(timezone.utc).isoformat()
    detail_str = json.dumps(detail) if detail and not isinstance(detail, str) else (detail or "")
    try:
        with get_db() as db:
            db.execute("""
                INSERT INTO activity_log (player_id, email, action, detail, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (player_id or "", email or "", action, detail_str, now))
    except Exception as e:
        logger.warning("Activity log failed: %s", e)
    return now


def save_activity_to_delta(execute_sql_fn, player_id, email, action, detail, created_at):
    """Best-effort write activity to Delta table for persistence."""
    import json
    detail_str = json.dumps(detail) if detail and not isinstance(detail, str) else (detail or "")
    try:
        execute_sql_fn(
            f"""
            INSERT INTO {DELTA_ACTIVITY_TABLE}
            (player_id, email, action, detail, created_at)
            VALUES (:player_id, :email, :action, :detail, :created_at)
            """,
            parameters={
                "player_id": player_id or "",
                "email": email or "",
                "action": action,
                "detail": detail_str,
                "created_at": created_at,
            }
        )
    except Exception as e:
        logger.warning("Delta activity log failed: %s", e)
