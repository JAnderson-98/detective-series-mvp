#!/bin/bash
set -e

# ============================================================
# Databricks Detective Series — One-Command Deployment
# ============================================================
# This script deploys the Detective Series app into your
# Databricks Free Edition workspace. Run it once after signing up.
#
# Prerequisites:
#   1. A Databricks Free Edition account (or any workspace)
#   2. Databricks CLI installed: brew tap databricks/tap && brew install databricks
#   3. Authenticated: databricks auth login <your-workspace-url>
# ============================================================

echo ""
echo "=========================================="
echo "  Databricks Detective Series - Deploy"
echo "=========================================="
echo ""

# --- Detect workspace URL ---
WORKSPACE_URL=$(databricks auth env 2>/dev/null | grep DATABRICKS_HOST | cut -d= -f2 || true)
if [ -z "$WORKSPACE_URL" ]; then
    echo "ERROR: Not authenticated with Databricks."
    echo ""
    echo "Run:  databricks auth login <your-workspace-url>"
    echo "Example: databricks auth login https://dbc-abc123.cloud.databricks.com"
    exit 1
fi
echo "Workspace: $WORKSPACE_URL"

# --- Get current user ---
USER_EMAIL=$(databricks current-user me 2>/dev/null | grep userName | head -1 | sed 's/.*"userName":"\([^"]*\)".*/\1/' || true)
if [ -z "$USER_EMAIL" ]; then
    USER_EMAIL=$(databricks current-user me --output json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin)['userName'])" 2>/dev/null || echo "unknown")
fi
echo "User: $USER_EMAIL"
echo ""

DEPLOY_PATH="/Workspace/Users/$USER_EMAIL/detective-series"
APP_NAME="detective-series"

# --- Upload app files ---
echo "[1/3] Uploading app files to workspace..."
databricks workspace mkdirs "$DEPLOY_PATH" 2>/dev/null || true
databricks workspace mkdirs "$DEPLOY_PATH/cases" 2>/dev/null || true
databricks workspace mkdirs "$DEPLOY_PATH/routes" 2>/dev/null || true
databricks workspace mkdirs "$DEPLOY_PATH/services" 2>/dev/null || true
databricks workspace mkdirs "$DEPLOY_PATH/frontend_dist" 2>/dev/null || true
databricks workspace mkdirs "$DEPLOY_PATH/frontend_dist/assets" 2>/dev/null || true

# Upload entry point and config
databricks workspace import "$DEPLOY_PATH/main.py" --file app/main.py --overwrite --format AUTO --language PYTHON
databricks workspace import "$DEPLOY_PATH/config.py" --file app/config.py --overwrite --format AUTO --language PYTHON
databricks workspace import "$DEPLOY_PATH/models.py" --file app/models.py --overwrite --format AUTO --language PYTHON
databricks workspace import "$DEPLOY_PATH/errors.py" --file app/errors.py --overwrite --format AUTO --language PYTHON
databricks workspace import "$DEPLOY_PATH/logging_config.py" --file app/logging_config.py --overwrite --format AUTO --language PYTHON
databricks workspace import "$DEPLOY_PATH/app.yaml" --file app/app.yaml --overwrite --format AUTO
databricks workspace import "$DEPLOY_PATH/requirements.txt" --file app/requirements.txt --overwrite --format AUTO

# Upload route modules
for f in app/routes/*.py; do
    databricks workspace import "$DEPLOY_PATH/routes/$(basename $f)" --file "$f" --overwrite --format AUTO --language PYTHON
done

# Upload service modules
for f in app/services/*.py; do
    databricks workspace import "$DEPLOY_PATH/services/$(basename $f)" --file "$f" --overwrite --format AUTO --language PYTHON
done

# Upload case files
for f in app/cases/*.json; do
    databricks workspace import "$DEPLOY_PATH/cases/$(basename $f)" --file "$f" --overwrite --format AUTO
done

# Upload frontend
databricks workspace import-dir app/frontend_dist "$DEPLOY_PATH/frontend_dist" --overwrite

echo "  Files uploaded to $DEPLOY_PATH"

# --- Create or update the app ---
echo "[2/3] Creating Databricks App..."
APP_EXISTS=$(databricks apps get "$APP_NAME" 2>/dev/null | grep '"name"' || true)
if [ -z "$APP_EXISTS" ]; then
    databricks apps create "$APP_NAME" --description "Databricks Detective Series - Gamified SQL learning" 2>/dev/null || true
    echo "  App '$APP_NAME' created"
else
    echo "  App '$APP_NAME' already exists"
fi

# --- Deploy ---
echo "[3/3] Deploying..."
DEPLOY_RESULT=$(databricks apps deploy "$APP_NAME" --source-code-path "$DEPLOY_PATH" 2>&1)
echo "$DEPLOY_RESULT" | grep -q "SUCCEEDED" && echo "  Deployment successful!" || echo "  Deploying... (may take 1-2 minutes)"

# --- Get app URL ---
APP_URL=$(databricks apps get "$APP_NAME" 2>/dev/null | grep '"url"' | head -1 | sed 's/.*"url":"\([^"]*\)".*/\1/' || true)

echo ""
echo "=========================================="
echo "  Deployment Complete!"
echo "=========================================="
echo ""
if [ -n "$APP_URL" ]; then
    echo "  App URL:   $APP_URL"
    echo "  Booth URL: ${APP_URL}booth"
else
    echo "  App URL will be available in ~1 minute."
    echo "  Run: databricks apps get $APP_NAME"
fi
echo ""
echo "  Open the App URL in your browser to start playing!"
echo ""
