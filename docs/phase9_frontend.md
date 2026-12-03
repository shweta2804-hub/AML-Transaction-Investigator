# Phase 9 — React Frontend

> Uses live backend responses only; no hardcoded metrics.

## Stack
React 18, Vite 5, TypeScript 5, React Router 6. Node 22 build (Docker). Served by nginx in Compose.

## Pages
1. **Login** — email/password → JWT stored in `localStorage`.
2. **Dashboard** — real counts (transactions, scored, coverage %, category distribution, investigations by status, recent).
3. **Transaction Explorer** — search + paginated table (limit/offset), risk badges.
4. **Transaction Details** — amounts, accounts, risk panel or explicit "no stored score".
5. **Investigation Workspace** — start a Phase 8 investigation for a txn.
6. **Investigation History** — list investigations.
7. **Investigation Report** — conclusion + facts / model signals / network / patterns / hypotheses / limitations.
8. **Profile** — current user.

## Structure
- `src/api.ts` — fetch wrapper (Bearer token, `VITE_API_BASE` default `/api`).
- `src/auth.ts` — login/me/logout.
- `src/components.tsx` — Layout (sidebar), RiskBadge, Loading/Empty/Error, `useAsync`.
- `src/pages.tsx` — page components.
- `src/styles.css` — professional dark compliance theme, responsive.

## API base / proxy
`VITE_API_BASE=/api`. In Compose, nginx proxies `/api/` → `http://api:8000/` (strips `/api`). In dev, Vite proxies `/api`→`localhost:8000`.

## Build & test
```
docker run --rm -v "$PWD/frontend:/app" -w /app node:22-bookworm-slim \
  sh -c "npm install && npm test && npm run build"
```
- Vitest: 1 passed (login renders).
- `tsc --noEmit && vite build`: success (37 modules, ~177 kB JS).

## Notes / limitations
- Native `.node` modules are blocked on the host (Application Control policy) → build/test must run in a Linux container.
- No client-side secrets; token in localStorage (acceptable for local portfolio; use httpOnly cookie for stronger posture).