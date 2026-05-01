"""Client for the Central Global Leaderboard API.

Auth: every authoritative call carries the app's Databricks Apps
service-principal Bearer token, resolved per-request via
`databricks.sdk.core.Config().authenticate()`, plus an `X-Workspace-Host`
header. The leaderboard validates the token server-side by calling
`GET /api/2.0/preview/scim/v2/Me` on the supplied host; the workspace
identity used for score attribution is the host the token was validated
against (never any client-supplied value). The SDK pulls a fresh
credential on each call so platform-managed token rotation is transparent.
No credentials are stored or held beyond the lifetime of the request.
"""

import logging
import time
from datetime import datetime, timezone

import httpx

from config import (
    GLOBAL_LEADERBOARD_URL, DATABRICKS_HOST,
    compute_score, MAX_SCORE, MIN_SCORE,
)

logger = logging.getLogger("detective.global_leaderboard")

_leaderboard_cache: dict = {"data": None, "fetched_at": 0}
CACHE_TTL = 30  # seconds


# --- Auth header helpers ---

def _auth_headers() -> dict | None:
    """Build authenticated headers using the app's service principal credentials.

    Reads fresh on each call so platform-rotated tokens are picked up. Returns
    None if the SDK can't resolve credentials (e.g. running outside Apps).
    """
    try:
        from databricks.sdk.core import Config
        cfg = Config()
        auth = cfg.authenticate()  # {'Authorization': 'Bearer <current-token>'}
        if not auth or "Authorization" not in auth:
            return None
        # Prefer SDK-resolved host (always normalised to https://...) over the
        # config var, which on some platforms is set without scheme.
        ws_host = (cfg.host or DATABRICKS_HOST or "").rstrip("/")
        if ws_host and not ws_host.startswith("https://"):
            ws_host = "https://" + ws_host
        return {
            **auth,
            "X-Workspace-Host": ws_host,
            "Content-Type": "application/json",
        }
    except Exception as e:
        logger.warning("Failed to resolve SDK auth: %s", e)
        return None


def _public_headers() -> dict:
    """Headers for a public read (no auth)."""
    return {"Content-Type": "application/json"}


def is_configured() -> bool:
    """Check if global leaderboard is available (URL set + workspace host known)."""
    return bool(GLOBAL_LEADERBOARD_URL and DATABRICKS_HOST)


# --- Authoritative writes (use the app's service principal token) ---

def register_player_globally(username: str, deployment_id: str = "") -> dict | None:
    """Register a player with the global leaderboard. Returns the API response or None on failure."""
    if not GLOBAL_LEADERBOARD_URL:
        return None
    headers = _auth_headers()
    if not headers:
        logger.warning("No auth credentials available — skipping global registration")
        return None
    try:
        resp = httpx.post(
            f"{GLOBAL_LEADERBOARD_URL}/api/v1/register-player",
            headers=headers,
            json={"username": username, "deployment_id": deployment_id},
            timeout=5,
        )
        if resp.status_code == 200:
            return resp.json()
        logger.warning("Global register failed: %d %s", resp.status_code, resp.text[:200])
        return None
    except Exception as e:
        logger.warning("Global register error: %s", e)
        return None


def submit_score_globally(
    player_name: str, case_id: str, score: int,
    solve_time: int, attempts: int, first_try: bool, hints_used: int,
):
    """Submit a score to the global leaderboard. Fire-and-forget.

    Validates the score locally before submitting — recomputes from raw inputs
    and rejects if the claimed score doesn't match. This prevents tampered
    scores from reaching the global API even if the local app code is modified.
    """
    if not GLOBAL_LEADERBOARD_URL:
        return
    headers = _auth_headers()
    if not headers:
        logger.warning("No auth credentials available — skipping global score submission")
        return

    # Local validation: recompute and verify
    wrong_guesses = max(0, attempts - 1)
    expected_score = compute_score(solve_time, wrong_guesses, hints_used)
    if score != expected_score:
        logger.warning(
            "Score validation failed: claimed %d, expected %d (time=%d, attempts=%d, hints=%d). Rejecting.",
            score, expected_score, solve_time, attempts, hints_used,
        )
        return
    if not (MIN_SCORE <= score <= MAX_SCORE):
        logger.warning("Score out of bounds: %d. Rejecting.", score)
        return

    timestamp = datetime.now(timezone.utc).isoformat()
    try:
        resp = httpx.post(
            f"{GLOBAL_LEADERBOARD_URL}/api/v1/submit-score",
            headers=headers,
            json={
                "player_name": player_name,
                "case_id": case_id,
                "score": score,
                "solve_time_seconds": solve_time,
                "attempts": attempts,
                "first_try": first_try,
                "hints_used": hints_used,
                "timestamp": timestamp,
            },
            timeout=5,
        )
        if resp.status_code == 200:
            logger.info("Global score submitted: %s %s %d", player_name, case_id, score)
        else:
            logger.warning("Global score submit failed: %d %s", resp.status_code, resp.text[:200])
    except Exception as e:
        logger.warning("Global score submit error: %s", e)


# --- Public reads (no auth) ---

def check_name_globally(name: str) -> dict | None:
    """Check if a username is available globally. Returns the API response or None on failure.

    No auth required — this is a public read on the leaderboard service.
    """
    if not GLOBAL_LEADERBOARD_URL:
        return None
    try:
        resp = httpx.get(
            f"{GLOBAL_LEADERBOARD_URL}/api/v1/check-name/{name}",
            headers=_public_headers(),
            timeout=5,
        )
        if resp.status_code == 200:
            return resp.json()
        return None
    except Exception as e:
        logger.warning("Global name check error: %s", e)
        return None


def _sanitize_leaderboard_response(data: dict) -> dict:
    """Validate and sanitize leaderboard JSON from the external Railway API.

    Enforces expected schema so that a compromised or malformed Railway response
    cannot inject unexpected fields or oversized strings into the frontend.
    """
    if not isinstance(data, dict):
        return {"leaderboard": []}
    entries = data.get("leaderboard", [])
    if not isinstance(entries, list):
        return {"leaderboard": []}
    sanitized = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        sanitized.append({
            "display_name":       str(entry.get("display_name", ""))[:50],
            "total_score":        int(entry.get("total_score", 0)),
            "solve_time_seconds": int(entry.get("solve_time_seconds", 0)),
            "cases_solved":       int(entry.get("cases_solved", 0)),
            "first_try_cases":    str(entry.get("first_try_cases", "") or "")[:200],
            "hints_used":         int(entry.get("hints_used", 0)),
        })
    return {"leaderboard": sanitized}


def get_global_leaderboard(case_id: str = None, date_from: str = None, date_to: str = None) -> dict | None:
    """Fetch the global leaderboard with caching."""
    if not GLOBAL_LEADERBOARD_URL:
        return None

    cache_key = f"leaderboard:{case_id or 'all'}:{date_from}:{date_to}"
    now = time.time()
    if not date_from and not date_to and _leaderboard_cache.get(cache_key) and now - _leaderboard_cache.get(f"{cache_key}_ts", 0) < CACHE_TTL:
        return _leaderboard_cache[cache_key]

    try:
        qp = []
        if case_id and case_id != "all":
            qp.append(f"case_id={case_id}")
        if date_from:
            qp.append(f"date_from={date_from}")
        if date_to:
            qp.append(f"date_to={date_to}")
        params = "?" + "&".join(qp) if qp else ""
        resp = httpx.get(
            f"{GLOBAL_LEADERBOARD_URL}/api/v1/leaderboard{params}",
            headers=_public_headers(),
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json()
            data = _sanitize_leaderboard_response(data)
            _leaderboard_cache[cache_key] = data
            _leaderboard_cache[f"{cache_key}_ts"] = now
            return data
        return None
    except Exception as e:
        logger.warning("Global leaderboard fetch error: %s", e)
        return None


def get_global_stats() -> dict | None:
    """Fetch global stats with caching."""
    if not GLOBAL_LEADERBOARD_URL:
        return None

    now = time.time()
    if _leaderboard_cache.get("stats") and now - _leaderboard_cache.get("stats_ts", 0) < CACHE_TTL:
        return _leaderboard_cache["stats"]

    try:
        resp = httpx.get(
            f"{GLOBAL_LEADERBOARD_URL}/api/v1/stats",
            headers=_public_headers(),
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json()
            _leaderboard_cache["stats"] = data
            _leaderboard_cache["stats_ts"] = now
            return data
        return None
    except Exception as e:
        logger.warning("Global stats fetch error: %s", e)
        return None
