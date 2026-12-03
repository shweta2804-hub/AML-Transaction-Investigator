# Phase 9 — API Reference

Base URL: `http://localhost:8080/api` (via frontend proxy) or `http://localhost:8001` (direct).
Auth: `Authorization: Bearer <access_token>` on all endpoints except `/auth/login` and `/health`.
Errors: `{"detail": "..."}` with 400/401/403/404/409/422/500.

| Method | Path | Auth | Body | Response |
|---|---|---|---|---|
| GET | `/health` | none | — | `{status}` |
| POST | `/auth/login` | none | `{email,password}` | `{access_token,token_type,role,email}` |
| GET | `/auth/me` | user | — | user |
| GET | `/auth/admin-only` | admin | — | `{role,email}` (403 for analyst) |
| GET | `/dashboard` | user | — | metrics (counts, coverage, distribution, recent) |
| GET | `/transactions` | user | `amount_min,amount_max,currency,from_ts,to_ts,from_account,to_account,limit,offset` | `{items,total,limit,offset}` |
| GET | `/transactions/{txn_id}` | user | — | transaction + accounts + `has_risk_score` + risk |
| GET | `/transactions/{txn_id}/risk` | user | — | `{available,...}` or unavailable |
| POST | `/investigations` | user | `{txn_id}` | `{investigation_id,status}` (201; existing active returned) |
| GET | `/investigations` | user | `limit,offset` | list |
| GET | `/investigations/{id}` | user | — | status/priority/timestamps |
| GET | `/investigations/{id}/events` | user | — | audit events |
| PATCH | `/investigations/{id}/notes` | user | `{notes}` | updated investigation |
| GET | `/investigations/{id}/report` | user | — | structured report |

## Status codes
200 OK · 201 Created · 401 unauthenticated · 403 insufficient role · 404 not found · 422 validation · 409 duplicate (reserved).

## Example
```
curl -s localhost:8080/api/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@aml.local","password":"..."}'
# use returned access_token as Bearer for subsequent calls
```