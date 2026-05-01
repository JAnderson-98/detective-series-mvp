# Databricks Detective Series

Gamified SQL learning app deployed as a Databricks App.

**Backend:** FastAPI + Databricks SDK · **Frontend:** React 18 + Vite + Recharts · **Data:** Unity Catalog + Genie AI

## Repo Structure

### Deployment (required to run the app)

These files are deployed to the Databricks workspace and are **all that's needed** to run the app.

```
app.yaml                    # Databricks App config (entrypoint, env vars)
                            #   No secrets required for default install.
requirements.txt            # Python dependencies (installed at deploy time)
main.py                     # FastAPI app entry point + startup lifecycle
config.py                   # All configuration (env vars, table names, paths)
models.py                   # Pydantic request/response models
errors.py                   # Centralised error handlers
logging_config.py           # Structured JSON logging

routes/
  __init__.py
  cases.py                  # Case browsing, data generation, hints, evidence room
  query.py                  # SQL execution + Genie AI chat
  leaderboard.py            # Scoring, leaderboard, admin endpoints

services/
  __init__.py
  sql.py                    # WorkspaceClient + SQL warehouse management
  genie.py                  # Genie API token + space creation
  leaderboard.py            # SQLite + Delta table persistence, rate limiting
  data_generator.py         # Synthetic data generation for all 5 cases

cases/
  spark_trophy_case_001.json
  impostor_account_case_002.json
  lakeview_lurgy_case_003.json
  short_changed_case_004.json
  defective_delivery_case_005.json

frontend_dist/              # Pre-built React app (served as static files)
  index.html                # Main app
  booth.html                # Live event display
  assets/                   # Compiled JS + CSS bundles
  images/                   # Case banners, evidence board
```

### Development only (NOT deployed)

```
frontend/                   # React source code (npm run build → frontend_dist/)
  src/
    App.jsx                 # Root component
    components/             # All UI components (14 files)
    utils/                  # API client, constants, helpers
  public/                   # Static assets (copied to frontend_dist/ on build)
  package.json              # Node dependencies
  vite.config.js            # Build config

tests/                      # Pytest test suite
  test_routes/              # Route endpoint tests
  test_services/            # Service unit tests
conftest.py                 # Shared test fixtures
pytest.ini                  # Pytest config

deploy.sh                   # CLI deployment script (alternative to notebook deploy)
```

## Deploying

The app auto-provisions on first startup: generates synthetic data, creates tables, sets up Genie space, initialises leaderboard. Only the files listed under **Deployment** above need to be in the workspace.

### Prerequisites

1. A Databricks workspace (Free Edition works)
2. A SQL warehouse (the app auto-discovers the first available one)

No Databricks Secrets are required. Authentication to the external global
leaderboard uses the app's Databricks Apps service-principal credentials,
which the Databricks SDK resolves per-request via
`Config().authenticate()`. Platform-managed token rotation is transparent;
no long-lived credentials are stored anywhere.

### Deploy via CLI

```bash
# Requires authenticated Databricks CLI
./deploy.sh
```

### Deploy manually

1. Upload all **Deployment** files to `/Workspace/Users/<you>/detective-series/`
2. Create a Databricks App named `detective-series`
3. Deploy the app with source code path pointing to the uploaded folder

## Development

```bash
# Backend — no local server, deploy to workspace to test
# Frontend
cd frontend && npm install && npm run build    # outputs to frontend_dist/
# Tests
pip install -r requirements.txt && pytest
```
