"""Leaderboard, scoring, and solve routes."""
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Request, HTTPException

from models import SuspectGuess, NumberGuess
from services.sql import execute_sql
from services.leaderboard import check_rate_limit, get_db, save_score, log_activity, save_activity_to_delta
from config import DELTA_LEADERBOARD_TABLE, ADMIN_EMAILS


def _require_admin(request: Request):
    """Verify the request is from an admin user. Raises 403 if not."""
    if not ADMIN_EMAILS:
        raise HTTPException(status_code=403, detail="Admin endpoints are disabled. Set ADMIN_EMAILS to enable.")
    email = request.headers.get("X-Forwarded-Email", "").lower()
    if email not in ADMIN_EMAILS:
        raise HTTPException(status_code=403, detail="Admin access required")

logger = logging.getLogger("detective.leaderboard")

router = APIRouter()

_cases = {}
_active_case_id = None

def init(cases, active_case_id):
    global _cases, _active_case_id
    _cases = cases
    _active_case_id = active_case_id

def _get_case(case_id=None):
    cid = case_id or _active_case_id
    if cid and cid in _cases:
        return _cases[cid]
    if _cases:
        return next(iter(_cases.values()))
    return None


@router.post("/api/solve")
async def solve_case(guess: SuspectGuess, request: Request):
    """Check if the detective's guess is correct. Supports multi-phase cases."""
    # Rate limit: 3 solve attempts per 30 seconds per user
    rate_key = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or (request.client.host if request.client else "unknown")
    )
    if not check_rate_limit(f"solve:{rate_key}", window=30, max_hits=3):
        raise HTTPException(status_code=429, detail="Take your time, detective. Review the evidence before guessing again.")
    user_email = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or request.headers.get("X-Forwarded-Preferred-Username")
        or "unknown"
    )

    case_data = _get_case(guess.case_id)
    if not case_data:
        raise HTTPException(status_code=404, detail="Case not found")

    phases = case_data.get("phases", [])
    phase_idx = guess.phase - 1

    if phases and 0 <= phase_idx < len(phases):
        phase = phases[phase_idx]
        correct = phase["correct_suspect"].lower().strip()
    else:
        correct = case_data["correct_suspect"].lower().strip()

    guessed = guess.suspect_name.lower().strip()
    is_correct = guessed == correct or correct in guessed

    result = {
        "correct": is_correct,
        "suspect_guessed": guess.suspect_name,
        "phase": guess.phase,
    }

    if is_correct:
        is_final_phase = guess.phase >= len(phases) if phases else True

        if is_final_phase:
            # Final phase — full scoring and leaderboard
            solve_time = guess.solve_time_seconds or 0
            wrong_guesses = max(0, guess.attempts - 1)
            # Count hints used for this case
            hints_count = 0
            pid = guess.player_id or guess.player_name
            if pid and case_data.get("case_id"):
                try:
                    with get_db() as db:
                        row = db.execute(
                            "SELECT COUNT(*) as cnt FROM hints_used WHERE player_id = ? AND case_id = ?",
                            (pid, case_data["case_id"])
                        ).fetchone()
                        hints_count = row["cnt"] if row else 0
                except Exception:
                    pass
            score = max(100, min(1000, 1000 - solve_time - (wrong_guesses * 150) - (hints_count * 50)))

            result["score"] = score
            result["solve_time_seconds"] = solve_time
            result["attempts"] = guess.attempts
            result["hints_used"] = hints_count
            result["first_try"] = wrong_guesses == 0
            result["explanation"] = phase.get("solution_explanation", case_data.get("solution_explanation", ""))
            result["message"] = "CASE CLOSED! Outstanding detective work!"
            result["phase_complete"] = True
            result["case_complete"] = True

            if guess.player_name:
                save_score(
                    case_data["case_id"], score, solve_time, guess.attempts,
                    guess.player_name, guess.player_id, user_email, wrong_guesses == 0,
                    execute_sql_fn=execute_sql,
                )
            # Log correct solve
            try:
                created_at = log_activity(guess.player_id or guess.player_name, user_email, "solve",
                                          {"case_id": case_data["case_id"], "correct": True, "score": score, "phase": guess.phase})
                save_activity_to_delta(execute_sql, guess.player_id or guess.player_name, user_email, "solve",
                                       {"case_id": case_data["case_id"], "correct": True, "score": score, "phase": guess.phase}, created_at)
            except Exception:
                pass
        else:
            # Phase complete but not final — transition to next phase
            result["phase_complete"] = True
            result["case_complete"] = False
            result["next_phase"] = guess.phase + 1
            result["transition_message"] = phase.get("transition_message", "Good work! But the investigation continues...")
            result["explanation"] = phase.get("solution_explanation", "")
            result["message"] = f"Phase {guess.phase} complete!"
    else:
        # Wrong guess — check for specific feedback
        wrong_feedback = None
        if phases and 0 <= phase_idx < len(phases):
            wrong_feedback = phases[phase_idx].get("wrong_suspect_feedback", {}).get(guess.suspect_name)
        result["message"] = wrong_feedback or "That's not our culprit, detective. Review the evidence again."
        result["score"] = 0
        # Log incorrect solve attempt
        try:
            created_at = log_activity(guess.player_id or guess.player_name, user_email, "solve",
                                      {"case_id": case_data.get("case_id"), "correct": False, "suspect_guessed": guess.suspect_name, "phase": guess.phase})
            save_activity_to_delta(execute_sql, guess.player_id or guess.player_name, user_email, "solve",
                                   {"case_id": case_data.get("case_id"), "correct": False, "suspect_guessed": guess.suspect_name, "phase": guess.phase}, created_at)
        except Exception:
            pass

    return result


@router.post("/api/solve-number")
async def solve_number(guess: NumberGuess, request: Request):
    """Check a numeric answer for phase 2 of cases like The Lakeview Lurgy."""
    rate_key = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or (request.client.host if request.client else "unknown")
    )
    if not check_rate_limit(f"solve:{rate_key}", window=30, max_hits=3):
        raise HTTPException(status_code=429, detail="Take your time, detective. Review the evidence before guessing again.")

    user_email = (
        request.headers.get("X-Forwarded-Email")
        or request.headers.get("X-Forwarded-User")
        or request.headers.get("X-Forwarded-Preferred-Username")
        or "unknown"
    )

    case_data = _get_case(guess.case_id)
    if not case_data:
        raise HTTPException(status_code=404, detail="Case not found")

    phases = case_data.get("phases", [])
    phase_idx = guess.phase - 1

    if not (phases and 0 <= phase_idx < len(phases)):
        raise HTTPException(status_code=400, detail="Invalid phase")

    phase = phases[phase_idx]
    if phase.get("phase_type") != "number":
        raise HTTPException(status_code=400, detail="This phase does not accept number answers")

    correct_answer = phase.get("correct_answer")
    is_correct = guess.answer == correct_answer

    result = {
        "correct": is_correct,
        "answer_given": guess.answer,
        "phase": guess.phase,
    }

    if is_correct:
        solve_time = guess.solve_time_seconds or 0
        wrong_guesses = max(0, guess.attempts - 1)
        # Count hints used
        hints_count = 0
        pid = guess.player_id or guess.player_name
        if pid and case_data.get("case_id"):
            try:
                with get_db() as db:
                    row = db.execute(
                        "SELECT COUNT(*) as cnt FROM hints_used WHERE player_id = ? AND case_id = ?",
                        (pid, case_data["case_id"])
                    ).fetchone()
                    hints_count = row["cnt"] if row else 0
            except Exception:
                pass
        score = max(100, min(1000, 1000 - solve_time - (wrong_guesses * 150) - (hints_count * 50)))

        result["score"] = score
        result["solve_time_seconds"] = solve_time
        result["attempts"] = guess.attempts
        result["hints_used"] = hints_count
        result["first_try"] = wrong_guesses == 0
        result["explanation"] = phase.get("solution_explanation", "")
        result["message"] = "CASE CLOSED! Outstanding detective work!"
        result["phase_complete"] = True
        result["case_complete"] = True

        if guess.player_name:
            save_score(
                case_data["case_id"], score, solve_time, guess.attempts,
                guess.player_name, guess.player_id, user_email, wrong_guesses == 0,
                execute_sql_fn=execute_sql,
            )
        # Log correct solve
        try:
            created_at = log_activity(guess.player_id or guess.player_name, user_email, "solve",
                                      {"case_id": case_data["case_id"], "correct": True, "score": score, "phase": guess.phase, "type": "number"})
            save_activity_to_delta(execute_sql, guess.player_id or guess.player_name, user_email, "solve",
                                   {"case_id": case_data["case_id"], "correct": True, "score": score, "phase": guess.phase, "type": "number"}, created_at)
        except Exception:
            pass
    else:
        wrong_feedback = phase.get("wrong_answer_feedback", "That's not the right number, detective. Check your filters and try again.")
        result["message"] = wrong_feedback
        result["score"] = 0
        # Log incorrect solve attempt
        try:
            created_at = log_activity(guess.player_id or guess.player_name, user_email, "solve",
                                      {"case_id": case_data.get("case_id"), "correct": False, "answer_given": guess.answer, "phase": guess.phase, "type": "number"})
            save_activity_to_delta(execute_sql, guess.player_id or guess.player_name, user_email, "solve",
                                   {"case_id": case_data.get("case_id"), "correct": False, "answer_given": guess.answer, "phase": guess.phase, "type": "number"}, created_at)
        except Exception:
            pass

    return result


@router.get("/api/leaderboard")
async def get_leaderboard(case_id: str = None):
    """Return the leaderboard — global Railway data if configured, otherwise local SQLite."""
    from services.global_leaderboard import get_global_leaderboard, is_configured
    if is_configured():
        data = get_global_leaderboard(case_id=case_id)
        if data is not None:
            return data

    # Fallback: local SQLite
    try:
        with get_db() as db:
            if case_id and case_id != "all":
                rows = db.execute("""
                    SELECT player_name as display_name,
                           score as total_score,
                           solve_time_seconds,
                           attempts,
                           1 as cases_solved,
                           CASE WHEN first_try THEN case_id ELSE NULL END as first_try_cases
                    FROM scores
                    WHERE case_id = ?
                    ORDER BY total_score DESC, solve_time_seconds ASC
                    LIMIT 50
                """, (case_id,)).fetchall()
            else:
                rows = db.execute("""
                    SELECT s.player_name as display_name,
                           SUM(s.score) as total_score,
                           MAX(s.solve_time_seconds) as solve_time_seconds,
                           COUNT(DISTINCT s.case_id) as cases_solved,
                           GROUP_CONCAT(CASE WHEN s.first_try THEN s.case_id END) as first_try_cases,
                           COALESCE(h.hint_count, 0) as hints_used
                    FROM scores s
                    LEFT JOIN (
                        SELECT player_id, COUNT(*) as hint_count
                        FROM hints_used GROUP BY player_id
                    ) h ON s.player_id = h.player_id
                    GROUP BY s.player_id
                    ORDER BY total_score DESC, solve_time_seconds ASC
                    LIMIT 50
                """).fetchall()
            return {"leaderboard": [dict(r) for r in rows]}
    except Exception:
        return {"leaderboard": []}


@router.get("/api/stats")
async def get_event_stats():
    """Event statistics for the booth display — pulls from Railway if configured."""
    from services.global_leaderboard import get_global_stats, is_configured
    if is_configured():
        data = get_global_stats()
        if data is not None:
            return data

    # Fallback: local SQLite
    with get_db() as db:
        total_players = db.execute("SELECT COUNT(DISTINCT player_id) as cnt FROM scores").fetchone()["cnt"]
        total_solves = db.execute("SELECT COUNT(*) as cnt FROM scores").fetchone()["cnt"]
        first_try_count = db.execute("SELECT COUNT(*) as cnt FROM scores WHERE first_try = 1").fetchone()["cnt"]
        case_counts = db.execute("SELECT case_id, COUNT(*) as cnt FROM scores GROUP BY case_id").fetchall()
        recent = db.execute("""
            SELECT player_name, case_id, score, first_try, submitted_at
            FROM scores ORDER BY submitted_at DESC LIMIT 10
        """).fetchall()
        return {
            "total_players": total_players,
            "total_solves": total_solves,
            "first_try_solves": first_try_count,
            "cases": {r["case_id"]: r["cnt"] for r in case_counts},
            "recent_solves": [dict(r) for r in recent],
        }


@router.get("/api/delta-leaderboard")
async def get_delta_leaderboard():
    """Return the leaderboard from the persistent Delta table.
    This survives app restarts (unlike SQLite which may be lost).
    """
    try:
        rows = execute_sql(f"""
            SELECT player_name as display_name,
                   SUM(CAST(score AS INT)) as total_score,
                   MAX(CAST(solve_time_seconds AS INT)) as solve_time_seconds,
                   COUNT(DISTINCT case_id) as cases_solved
            FROM {DELTA_LEADERBOARD_TABLE}
            GROUP BY player_id, player_name
            ORDER BY total_score DESC
            LIMIT 50
        """)
        return {"leaderboard": rows}
    except Exception as e:
        logger.warning("Delta leaderboard read error: %s", e)
        return {"leaderboard": []}


@router.get("/api/export")
async def export_scores(request: Request):
    """Export all scores as JSON for backup."""
    _require_admin(request)
    with get_db() as db:
        rows = db.execute("SELECT * FROM scores ORDER BY submitted_at").fetchall()
        return {"scores": [dict(r) for r in rows], "exported_at": datetime.now(timezone.utc).isoformat()}


# --- Admin Moderation Endpoints ---

@router.post("/api/admin/redact-name")
async def admin_redact_name(body: dict, request: Request):
    """Redact a player's display name to 'Redacted Detective'. Requires admin."""
    _require_admin(request)

    player_name = body.get("player_name")
    if not player_name:
        raise HTTPException(status_code=400, detail="player_name required")

    # Update in SQLite
    with get_db() as db:
        db.execute("UPDATE scores SET player_name = 'Redacted Detective' WHERE player_name = ?", (player_name,))

    # Update in Delta
    try:
        execute_sql(f"UPDATE {DELTA_LEADERBOARD_TABLE} SET player_name = 'Redacted Detective' WHERE player_name = :name",
                    parameters={"name": player_name})
    except Exception:
        pass

    return {"status": "ok", "redacted": player_name}


@router.delete("/api/admin/score")
async def admin_delete_score(body: dict, request: Request):
    """Delete a specific player's scores entirely. Requires admin."""
    _require_admin(request)

    player_name = body.get("player_name")
    if not player_name:
        raise HTTPException(status_code=400, detail="player_name required")

    with get_db() as db:
        db.execute("DELETE FROM scores WHERE player_name = ?", (player_name,))

    try:
        execute_sql(f"DELETE FROM {DELTA_LEADERBOARD_TABLE} WHERE player_name = :name",
                    parameters={"name": player_name})
    except Exception:
        pass

    return {"status": "ok", "deleted": player_name}


@router.get("/api/admin/players")
async def admin_list_players(request: Request):
    """List all players with their emails for admin review."""
    _require_admin(request)

    with get_db() as db:
        rows = db.execute("""
            SELECT player_name, email, COUNT(DISTINCT case_id) as cases,
                   SUM(score) as total_score, MIN(submitted_at) as first_seen
            FROM scores GROUP BY player_id
            ORDER BY first_seen DESC
        """).fetchall()
    return {"players": [dict(r) for r in rows]}
