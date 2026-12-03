# Phase 10 — Security Audit

> Assessment of the existing implementation. No penetration testing or formal certification was performed; this is a code/config review.

| # | Area | Finding | Severity | Remediation |
|---|---|---|---|---|
| 1 | Password hashing | bcrypt via passlib; no plaintext; no default creds in code | Info | None needed |
| 2 | JWT | HS256, 60-min expiry, `JWT_SECRET` from env; verified on each request | Low | Use a long random secret in prod (documented) |
| 3 | RBAC | `require_role` dependency; analyst/admin; admin-only route returns 403 for analyst | Info | None |
| 4 | Secrets | `.env` gitignored; `.env.example` placeholders only; no secrets in source | Info | Keep real `.env` out of VCS |
| 5 | SQL injection | All queries parameterized (SQLAlchemy bound params / ORM); no string interpolation of user input | Info | None |
| 6 | Input validation | Pydantic schemas on all bodies; query bounds (limit 1–200) | Info | None |
| 7 | CORS | Restricted to `CORS_ORIGINS` (default frontend origin) | Low | Set explicit prod origins |
| 8 | Error handling | Generic `{detail}`; no stack traces/creds leaked | Info | None |
| 9 | DB permissions | App uses a single role; investigation workers use `SET TRANSACTION READ ONLY` | Medium | Create a least-privilege `aml_readonly` role for workers (optional hardening) |
| 10 | Read-only workers | Write attempts blocked (tested) | Info | None |
| 11 | Controlled persistence | Only orchestrator writes investigations/events | Info | None |
| 12 | Prompt injection | DB text treated as data; deterministic conclusion unchanged (tested) | Info | None |
| 13 | Docker | No hardcoded secrets; env-driven; healthchecks; volume persistent | Low | Add frontend healthcheck (done) |
| 14 | Exposed ports | db 5433, api 8001, frontend 8080 on host | Medium | Bind to 127.0.0.1 or firewall in non-local use |
| 15 | Frontend token | JWT in `localStorage` | Medium | Use httpOnly cookie for stronger XSS posture (future) |
| 16 | Logs | No sensitive logging observed | Info | Keep it that way |

## Summary
No Critical/High issues found in code. Medium items are hardening opportunities (least-privilege DB role, token storage, host port binding). No claim of certification.