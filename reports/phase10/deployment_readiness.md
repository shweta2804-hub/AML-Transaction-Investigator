# Phase 10 — Deployment Readiness

## Compose services
| Service | Image/Build | Healthcheck | Depends on | Host port |
|---|---|---|---|---|
| db | postgres:16-alpine | `pg_isready` | — | 5433 |
| api | aml-py9 | `GET /health` | db (service_healthy) | 8001 |
| frontend | aml-frontend (node build + nginx) | `wget /` | api | 8080 |

## Verified
- **Persistent storage:** named volume `aml_pgdata` (unchanged across restarts).
- **Healthchecks:** db + api + frontend all defined.
- **Dependencies:** api waits for db healthy; frontend depends on api.
- **Env-driven:** all config via `.env` (gitignored); `.env.example` placeholders.
- **Internal networking:** api→`db:5432`; frontend nginx→`api:8000`.
- **Restart behavior:** `restart: unless-stopped` on all services.
- **No hardcoded secrets** in compose or code.

## Migration strategy
Alembic: `0001_initial` + `0002_users`. Apply with `alembic upgrade head` (documented). For a fresh DB, run migrations before first API start; existing volume retains data.

## Startup / shutdown
```
docker compose up -d      # start
docker compose ps         # status (all healthy)
docker compose down       # stop (volume preserved)
docker compose down -v    # DESTRUCTIVE: drops volume (avoid)
```

## Residual risks
- Host ports are fixed (5433/8001/8080) due to local conflicts; bind to localhost/firewall for non-local use.
- Single-host, single-process — appropriate for demo, not HA.
- No TLS (local only); terminate TLS at a reverse proxy if exposed.