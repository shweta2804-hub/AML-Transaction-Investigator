# Phase 10 — Hardening Summary

Changes applied in Phase 10 (minimal, no redesign):

| Change | File | Rationale |
|---|---|---|
| Frontend healthcheck | `docker-compose.yml` | Complete health coverage (db/api/frontend) |
| Phase 10 audit reports | `reports/phase10/*.md` | Portfolio evidence (security, perf, deployment, integration) |
| Portfolio README | `README.md` | Professional project entry point |
| Learning log update | `PROJECT_LEARNING_LOG.md` | Task 21 record |

## Verified properties (no code change needed)
- Passwords bcrypt-hashed; JWT 60-min expiry; RBAC enforced (analyst 403 on admin route).
- All SQL parameterized; Pydantic validation; pagination bounded (limit ≤ 200).
- Investigation workers read-only (`SET TRANSACTION READ ONLY`); only orchestrator persists.
- Labels table never referenced by operational code (isolation confirmed).
- `.env` gitignored; no secrets in source; CORS restricted.
- 5M-row table never fully loaded; all queries indexed/bounded.

## Recommended (not applied — optional future hardening)
- Least-privilege `aml_readonly` DB role for workers (currently single app role).
- Store JWT in httpOnly cookie instead of `localStorage` (XSS posture).
- Bind host ports to 127.0.0.1 / firewall for non-local deployment.
- Add TLS termination at a reverse proxy if exposed beyond localhost.

No security certification or penetration test was performed; this is a code/config review.