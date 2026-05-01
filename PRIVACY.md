# Privacy Notice — Databricks Detective Series

## Data Collected

The Detective Series app collects the following information when players participate:

| Data | Source | Purpose |
|------|--------|---------|
| Workspace email address | `X-Forwarded-Email` header (injected by Databricks platform) | Player identity, uniqueness enforcement |
| Display name (chosen by player) | Player-entered at game start | Leaderboard display |
| Solve scores, times, and attempt counts | Computed from gameplay | Leaderboard ranking |
| Hint usage counts | Tracked per case | Score calculation |
| Query activity metadata (length, tables referenced) | SQL query endpoint | Audit logging |

## Where Data Is Stored

1. **SQLite (local to app)** — an ephemeral in-container cache of scores, player names, and activity logs. Rebuilt from Delta on every app startup; no player data is retained on the app container after restart.

2. **Delta tables (workspace)** — `workspace.default.detective_leaderboard` and `workspace.default.detective_activity_log`. These are the durable store for all player data and are accessible to workspace admins via SQL.

3. **Global leaderboard (external service)** — if `GLOBAL_LEADERBOARD_URL` is configured, the display name, case ID, and score are submitted to an external leaderboard API. No personally identifiable information (email address) is included. Submissions are authenticated with the app's Databricks service-principal credentials; the leaderboard validates each call against the workspace's SCIM `/Me` endpoint before accepting it, and the workspace identity used for attribution is derived from that validated token rather than from any field in the request body. This data leaves the workspace and is subject to the external service's privacy policy.

## Who Can Access Data

- **Players** — can see their own scores and the global leaderboard (display names and scores only; emails are not shown on the leaderboard).
- **Workspace admins** — can query the Delta tables directly and access `GET /api/admin/players` which returns player names, emails, and scores.
- **External leaderboard operator** — receives workspace ID, display name, case ID, score, and solve metadata for each game completion. No email addresses are transmitted externally.

## Data Retention

Data persists as long as the Delta tables exist in the workspace. To remove all player data, drop the Delta tables — the SQLite cache is rebuilt from Delta on every restart, so there is nothing separate to clean up.

## Required Disclosure for Marketplace Installers

Before deploying this app to users, workspace admins should inform participants that:
- Their workspace email address will be recorded alongside their game score within this workspace
- Scores and display names (along with a non-identifying workspace ID) may be submitted to an external global leaderboard; no email addresses leave the workspace
- Workspace admins have access to the full player list including emails
