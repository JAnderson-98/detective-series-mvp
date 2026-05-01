# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 1.x     | ✅ Yes     |

## Reporting a Vulnerability

If you discover a security vulnerability in the Databricks Detective Series, please
**do not** open a public GitHub issue.

Instead, report it via email: **jim.anderson@databricks.com**.

Please include:
1. A description of the vulnerability and its potential impact
2. Steps to reproduce or a proof-of-concept
3. The version or commit hash you tested against

You can expect an initial response within **3 business days** and a resolution or
mitigation plan within **14 business days** for confirmed issues.

## Security Design

Key controls:

- Authentication delegated entirely to the Databricks Apps OAuth proxy
- No credentials stored in source code; default install requires no Databricks Secrets. The app authenticates each authoritative call to the global leaderboard with the app's Databricks Apps service-principal token, resolved per-request via the Databricks SDK (`databricks.sdk.core.Config().authenticate()`); the leaderboard validates the token server-side against the workspace's SCIM `/Me` endpoint before accepting writes. No long-lived credentials are stored on disk, in env, or in Databricks Secrets — and none are required.
- SQL injection prevention via multi-layer sanitization + parameterized queries
- No PII transmitted to any external service
- Rate limiting per authenticated user on all mutation endpoints
