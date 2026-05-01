"""Case investigation routes."""
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Request, HTTPException
from starlette.responses import StreamingResponse
import json as _json

from services.sql import execute_sql, get_workspace_client, get_warehouse_id
from services.leaderboard import check_rate_limit, get_db, log_activity, save_activity_to_delta
from services.genie import ensure_genie_space_for_case, delete_legacy_unified_space
from services.data_generator import (
    generate_synthetic_data, generate_case_002_data,
    generate_case_003_data, generate_case_004_data, generate_case_005_data
)
from config import CASE_TABLES, CASE_TABLE_MAP
from routes import query as query_router

logger = logging.getLogger("detective.cases")

router = APIRouter()

# These will be set by main.py during startup
_cases = {}
_active_case_id = None
_genie_space_ids: dict[str, str] = {}
_warehouse_id = None
_w = None
_data_generated = False


def init(cases, active_case_id, warehouse_id, genie_space_ids, w=None):
    global _cases, _active_case_id, _warehouse_id, _genie_space_ids, _w
    _cases = cases
    _active_case_id = active_case_id
    _warehouse_id = warehouse_id
    _genie_space_ids = genie_space_ids
    _w = w


def _register_case_space(case_id: str, space_id: str | None):
    """Register a per-case Genie space so /api/genie can find it."""
    if space_id:
        _genie_space_ids[case_id] = space_id
        query_router.register_genie_space(case_id, space_id)


def _get_case(case_id=None):
    cid = case_id or _active_case_id
    if cid and cid in _cases:
        return _cases[cid]
    if _cases:
        return next(iter(_cases.values()))
    return None


def _find_step(step_id: int, case_id: str = None):
    """Find a step by ID across both phase 1 and phase 2 steps."""
    case_data = _get_case(case_id)
    if not case_data:
        return None
    all_steps = case_data["investigation_steps"] + case_data.get("phase_2_steps", [])
    return next((s for s in all_steps if s["step_id"] == step_id), None)


@router.post("/api/setup")
async def setup_data(request: Request):
    """Trigger data generation with streaming progress updates."""
    user_email = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or request.headers.get("X-Forwarded-Preferred-Username")
        or "unknown"
    )

    def generate():
        import concurrent.futures
        global _data_generated
        w = _w
        warehouse_id = _warehouse_id
        total = 8  # 1 serial + legacy cleanup + 4 parallel + per-case genie + done

        # Step 0: One-time migration — delete legacy unified Genie space if present.
        try:
            delete_legacy_unified_space(w)
        except Exception as e:
            logger.warning("Legacy Genie cleanup failed (non-fatal): %s", e)

        # Step 1: Case 001 first (run serially — other cases may depend on shared warehouse state)
        yield _json.dumps({"step": 1, "total": total, "message": "Generating Case 001 — The Spark Trophy... (estimated time: ~2 minutes)"}) + "\n"
        try:
            generate_synthetic_data(w, warehouse_id)
        except Exception as e:
            yield _json.dumps({"step": 1, "total": total, "message": f"Warning: {e}", "error": True}) + "\n"

        # Create Case 001's Genie space now that its tables exist.
        yield _json.dumps({"step": 2, "total": total, "message": "Setting up Genie for Case 001..."}) + "\n"
        try:
            sid = ensure_genie_space_for_case(w, warehouse_id, "spark-001", CASE_TABLE_MAP["spark-001"])
            _register_case_space("spark-001", sid)
        except Exception as e:
            logger.error("Genie space setup error (spark-001): %s", e)

        # Steps 3–6: Cases 002–005 in parallel (no shared table dependencies)
        yield _json.dumps({"step": 3, "total": total, "message": "Generating Cases 002–005 in parallel..."}) + "\n"
        parallel_cases = [
            ("impostor-002", "Case 002 — The Impostor Account", lambda: generate_case_002_data(w, warehouse_id)),
            ("lurgy-003", "Case 003 — The Lakeview Lurgy", lambda: generate_case_003_data(w, warehouse_id)),
            ("short-004", "Case 004 — Short Changed", lambda: generate_case_004_data(w, warehouse_id)),
            ("defective-005", "Case 005 — The Defective Delivery", lambda: generate_case_005_data(w, warehouse_id)),
        ]
        completed_case_ids: list[str] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = {pool.submit(fn): (cid, name) for cid, name, fn in parallel_cases}
            for fut in concurrent.futures.as_completed(futs):
                cid, name = futs[fut]
                try:
                    fut.result()
                    completed_case_ids.append(cid)
                except Exception as e:
                    yield _json.dumps({"step": 4, "total": total, "message": f"Warning ({name}): {e}", "error": True}) + "\n"

        # Step 7: Per-case Genie setup for cases 002–005 (parallel — Genie create is ~1s each)
        yield _json.dumps({"step": 7, "total": total, "message": "Setting up Genie for Cases 002–005..."}) + "\n"
        def _create_space(cid):
            try:
                return cid, ensure_genie_space_for_case(w, warehouse_id, cid, CASE_TABLE_MAP[cid])
            except Exception as e:
                logger.error("Genie space setup error (%s): %s", cid, e)
                return cid, None
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for cid, sid in pool.map(_create_space, completed_case_ids):
                _register_case_space(cid, sid)

        _data_generated = True
        # Log that the user started the game
        try:
            created_at = log_activity(None, user_email, "setup", {"message": "User started the game"})
            save_activity_to_delta(execute_sql, None, user_email, "setup", {"message": "User started the game"}, created_at)
        except Exception:
            pass
        yield _json.dumps({"step": total, "total": total, "message": "Ready!", "done": True}) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@router.get("/api/cases")
async def list_cases():
    """Return a list of all available cases."""
    case_list = []
    for cid, cdata in _cases.items():
        case_list.append({
            "case_id": cid,
            "title": cdata["title"],
            "neighbourhood": cdata["neighbourhood"],
            "difficulty": cdata["difficulty"],
        })
    return {"cases": case_list}


@router.get("/api/case")
async def get_case(case_id: str | None = None):
    """Return the case briefing and metadata (without solution)."""
    case_data = _get_case(case_id)
    if not case_data:
        raise HTTPException(status_code=404, detail="Case not found")

    phases = case_data.get("phases", [])
    # Strip correct_suspect from phases for safety, but include phase_type and prompt
    safe_phases = []
    for p in phases:
        sp = {"phase_id": p["phase_id"], "label": p["label"]}
        if p.get("phase_type"):
            sp["phase_type"] = p["phase_type"]
        if p.get("prompt"):
            sp["prompt"] = p["prompt"]
        safe_phases.append(sp)

    safe_case = {
        "case_id": case_data["case_id"],
        "neighbourhood": case_data["neighbourhood"],
        "title": case_data["title"],
        "difficulty": case_data["difficulty"],
        "season": case_data.get("season", 1),
        "episode": case_data.get("episode", 1),
        "features_covered": case_data.get("features_covered", []),
        "briefing": case_data["briefing"],
        "suspects": case_data["suspects"],
        "total_steps": len(case_data["investigation_steps"]),
        "total_phase_2_steps": len(case_data.get("phase_2_steps", [])),
        "phases": safe_phases,
        "data_generation": case_data.get("data_generation"),
    }
    return safe_case


@router.get("/api/case/step/{step_id}")
async def get_step(step_id: int, case_id: str | None = None):
    """Return a specific investigation step."""
    step = _find_step(step_id, case_id)
    if not step:
        raise HTTPException(status_code=404, detail="Step not found")
    return {
        "step_id": step["step_id"],
        "title": step["title"],
        "instruction": step["instruction"],
    }


@router.post("/api/case/step/{step_id}/hint")
async def get_hint(step_id: int, request: Request, body: dict = {}):
    """Return the hint for a step. Costs 50 points. Tracks hint usage per player."""
    # Rate limit: 5 hint requests per 30 seconds per user
    rate_key = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or (request.client.host if request.client else "unknown")
    )
    if not check_rate_limit(f"hint:{rate_key}", window=30, max_hits=5):
        raise HTTPException(status_code=429, detail="Easy on the hints, detective!")
    case_id = body.get("case_id")
    player_id = body.get("player_id")
    step = _find_step(step_id, case_id)
    if not step:
        raise HTTPException(status_code=404, detail="Step not found")
    # Strip "Try: " prefix from SQL hints for easy copy-paste
    hint_text = step["hint"]
    if hint_text.startswith("Try: "):
        hint_text = hint_text[5:]
    elif hint_text.startswith("Try:"):
        hint_text = hint_text[4:].lstrip()
    # Track hint usage
    if player_id and case_id:
        try:
            with get_db() as db:
                db.execute("""
                    INSERT INTO hints_used (player_id, case_id, step_id, used_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(player_id, case_id, step_id) DO NOTHING
                """, (player_id, case_id, step_id, datetime.now(timezone.utc).isoformat()))
        except Exception as e:
            logger.warning("Hint tracking error: %s", e)
    # Log hint activity
    user_email = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or request.headers.get("X-Forwarded-Preferred-Username")
        or "unknown"
    )
    try:
        created_at = log_activity(player_id, user_email, "hint", {"case_id": case_id, "step_id": step_id})
        save_activity_to_delta(execute_sql, player_id, user_email, "hint", {"case_id": case_id, "step_id": step_id}, created_at)
    except Exception:
        pass

    return {"step_id": step["step_id"], "hint": hint_text, "cost": 50}


@router.get("/api/case/step/{step_id}/reveal")
async def get_reveal(step_id: int, case_id: str | None = None):
    """Return the reveal/analysis for a completed step."""
    step = _find_step(step_id, case_id)
    if not step:
        raise HTTPException(status_code=404, detail="Step not found")
    return {"step_id": step["step_id"], "reveal": step["reveal"]}


@router.get("/api/evidence/{case_id}")
async def get_evidence_room(case_id: str):
    """Return real row counts and column schemas for all tables in a case."""
    case_data = _get_case(case_id)
    if not case_data:
        raise HTTPException(status_code=404, detail="Case not found")

    tables_meta = case_data.get("data_generation", {}).get("tables", [])
    case_table_names = [ct["name"] for ct in tables_meta]

    def _load_table(t):
        name = t["name"]
        info = {"name": name, "row_count": t["row_count"], "columns": [], "primary_key": None, "foreign_keys": []}
        try:
            count_rows = execute_sql(f"SELECT COUNT(*) as cnt FROM {name}")
            if count_rows:
                info["row_count"] = count_rows[0].get("cnt", t["row_count"])
            desc = execute_sql(f"DESCRIBE {name}")
            info["columns"] = [{"name": c.get("col_name", c.get("column_name", "")),
                                "type": c.get("data_type", c.get("type", ""))}
                               for c in desc if c.get("col_name", c.get("column_name", ""))]
            for col in info["columns"]:
                cn = col["name"].lower()
                if cn.endswith("_id") and cn == name.rstrip("s") + "_id":
                    info["primary_key"] = col["name"]
                elif cn.endswith("_id"):
                    ref_table = cn.replace("_id", "")
                    for ct_name in case_table_names:
                        if ct_name == ref_table or ct_name == ref_table + "s" or ct_name == ref_table + "es":
                            info["foreign_keys"].append({"column": col["name"], "references": ct_name})
                            break
        except Exception as e:
            logger.warning("Evidence room error for %s: %s", name, e)
        return info

    import concurrent.futures as _cf
    with _cf.ThreadPoolExecutor(max_workers=max(1, len(tables_meta))) as pool:
        result = list(pool.map(_load_table, tables_meta))
    return {"case_id": case_id, "tables": result}
