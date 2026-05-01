"""Genie API integration — token management and per-case space creation."""
import json
import logging
import os

from config import GENIE_API_TOKEN

logger = logging.getLogger("detective.genie")

LEGACY_SPACE_TITLE = "Detective Agency - All Cases"


def get_genie_token(client):
    """Return the best available token for Genie API calls."""
    if GENIE_API_TOKEN:
        return GENIE_API_TOKEN
    try:
        result = client.config.authenticate()
        if isinstance(result, dict):
            auth = result.get("Authorization", "")
            if auth.startswith("Bearer "):
                return auth[7:]
        elif callable(result):
            headers = {}
            try:
                import concurrent.futures as _cf
                with _cf.ThreadPoolExecutor(max_workers=1) as _ex:
                    _ex.submit(result, headers).result(timeout=5)
            except Exception:
                pass
            auth = headers.get("Authorization", "")
            if auth.startswith("Bearer "):
                return auth[7:]
    except Exception as e:
        logger.debug("Token method 1 failed: %s", e)
    try:
        if getattr(client.config, 'token', None):
            return client.config.token
    except Exception as e:
        logger.debug("Token method 2 failed: %s", e)
    for env_var in ["DATABRICKS_TOKEN", "DATABRICKS_API_TOKEN"]:
        token = os.environ.get(env_var, "")
        if token:
            return token
    logger.warning("No Genie token available from any source")
    return None


def _auth_headers(client):
    token = get_genie_token(client)
    if not token:
        return None
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def ensure_genie_space_for_case(client, wh_id, case_id, tables):
    """Create or find the per-case Genie space. Returns space_id or None."""
    import httpx

    host = client.config.host.rstrip("/")
    headers = _auth_headers(client)
    if not headers:
        logger.warning("No token available for Genie API (case=%s)", case_id)
        return None

    title = f"Detective Agency - {case_id}"

    try:
        resp = httpx.get(f"{host}/api/2.0/genie/spaces", headers=headers, timeout=15)
        logger.info("Genie list spaces (case=%s): %d", case_id, resp.status_code)
        if resp.status_code == 200:
            for s in resp.json().get("spaces", []):
                if s.get("title") == title:
                    logger.info("Found existing Genie space for case=%s", case_id)
                    return s["space_id"]
    except Exception as e:
        logger.error("Error listing Genie spaces (case=%s): %s", case_id, e)

    tables_payload = [{"identifier": t} for t in sorted(tables)]
    serialized = json.dumps({"version": 2, "data_sources": {"tables": tables_payload}})

    try:
        resp = httpx.post(
            f"{host}/api/2.0/genie/spaces",
            headers=headers,
            json={
                "warehouse_id": wh_id,
                "serialized_space": serialized,
                "title": title,
                "description": f"Investigation data for Detective Series case {case_id}",
            },
            timeout=30,
        )
        resp.raise_for_status()
        space_id = resp.json().get("space_id")
        logger.info("Created Genie space for case=%s", case_id)
        return space_id
    except Exception as e:
        logger.error("Error creating Genie space (case=%s): %s", case_id, e)
        return None


def delete_legacy_unified_space(client):
    """One-time migration: delete the old 'Detective Agency - All Cases' space if present."""
    import httpx

    host = client.config.host.rstrip("/")
    headers = _auth_headers(client)
    if not headers:
        return

    try:
        resp = httpx.get(f"{host}/api/2.0/genie/spaces", headers=headers, timeout=15)
        if resp.status_code != 200:
            return
        for s in resp.json().get("spaces", []):
            if s.get("title") == LEGACY_SPACE_TITLE:
                space_id = s["space_id"]
                try:
                    d = httpx.delete(
                        f"{host}/api/2.0/genie/spaces/{space_id}",
                        headers=headers,
                        timeout=15,
                    )
                    logger.info("Deleted legacy Genie space (%s): %d", space_id, d.status_code)
                except Exception as e:
                    logger.warning("Failed to delete legacy Genie space %s: %s", space_id, e)
                return
    except Exception as e:
        logger.debug("Legacy space cleanup skipped: %s", e)
