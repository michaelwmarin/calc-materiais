# CalcMateriais — MVP v1.0 Implementation Plan

## Overview
Build the complete open-source (MIT) **CalcMateriais v1.0 MVP**, a module of the **CalcObra** suite for construction material estimation (masonry, base plastering/screed, tiles/flooring, and painting) with waste margins, consolidated shopping list, CSV/PDF reports with ABNT normative footer, JWT/session + optional TOTP 2FA authentication, admin panel, SMTP password recovery, and CalcObra Hub (`BASE_PATH`) compatibility.

## Project Type
**WEB (Full-Stack)** — FastAPI (Python 3.12) + PostgreSQL 16 + Redis 7 + Next.js (App Router, TypeScript, Tailwind CSS) + Nginx 1.27 Alpine.

## Success Criteria
1. All 4 calculation modules (`Alvenaria`, `Revestimento de Base`, `Pisos e Azulejos`, `Pintura`) implemented in isolated `backend/app/services/calculator.py` with comprehensive `pytest` unit tests passing.
2. Full Auth & Security stack: JWT + Redis session revocation, password change, optional 2FA (TOTP), SMTP password recovery, admin user & SMTP management.
3. Full Domain CRUD: Obras (with optional technical header), Cômodos/Superfícies, 3 cloneable project templates, Consolidated Shopping List with live waste % adjustment, CSV & PDF exports (with technical header + ABNT NBR 15575 / NBR 16280 normative footer).
4. Frontend builds cleanly (`npm run build`), passes TypeScript (`npx tsc --noEmit`) and ESLint (`npm run lint`) with zero warnings, and respects Next.js Router Cache guardrails (logout via `window.location.assign`, login cleanup on unmount, modal/loading reset in `finally`).
5. Production infrastructure ready: `BASE_PATH` support, `/health` endpoints, `docker-compose.yml`, `docker-compose.ghcr.yml`, `.github/workflows/docker-publish.yml`, `setup.sh --pull`, `scripts/reset_password.sh`, and `.dockerignore` excluding `.agents/` and `.ag-kit-backups/`.

## Tech Stack
- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, PyJWT, Passlib/bcrypt, PyOTP, ReportLab, Redis, PostgreSQL 16.
- **Frontend**: Next.js 15 (App Router), React 19, TypeScript (strict), Tailwind CSS v4, `@phosphor-icons/react`.
- **Proxy & Infra**: Nginx 1.27 Alpine (TLS 1.2/1.3 + security headers), Docker Compose, GitHub Actions GHCR publish workflow.

## Folder Structure
```text
/opt/calc-materiais
├── calc-materiais-mvp.md
├── DESIGN.md
├── .dockerignore
├── .gitignore
├── .env.example
├── docker-compose.yml
├── docker-compose.ghcr.yml
├── setup.sh
├── README.md
├── .github/workflows/docker-publish.yml
├── scripts/
│   └── reset_password.sh
├── infra/nginx/
│   ├── nginx.conf.template
│   └── entrypoint.sh
├── backend/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/0001_initial_schema.py
│   ├── app/
│   │   ├── main.py
│   │   ├── cli.py
│   │   ├── core/ (config.py, database.py, redis.py, security.py)
│   │   ├── models/ (user.py, project.py, room.py, setting.py, reset_token.py)
│   │   ├── schemas/ (auth.py, user.py, project.py, room.py, calculation.py, setting.py)
│   │   ├── services/ (calculator.py, aggregator.py, templates.py, email.py, exporter.py)
│   │   └── api/ (deps.py, routes/health.py, auth.py, users.py, settings.py, projects.py, rooms.py, templates.py)
│   └── tests/
│       ├── conftest.py
│       ├── test_calculator.py
│       ├── test_aggregator.py
│       └── test_api.py
└── frontend/
    ├── Dockerfile
    ├── .dockerignore
    ├── package.json
    ├── tsconfig.json
    ├── next.config.ts
    ├── postcss.config.mjs
    ├── eslint.config.mjs
    └── src/
        ├── app/
        │   ├── layout.tsx
        │   ├── globals.css
        │   ├── page.tsx
        │   ├── health/route.ts
        │   ├── login/page.tsx
        │   ├── recuperar-senha/page.tsx
        │   ├── redefinir-senha/page.tsx
        │   ├── obras/page.tsx
        │   ├── obras/[id]/page.tsx
        │   ├── conta/page.tsx
        │   └── configuracoes/page.tsx
        ├── components/ (Navbar, AuthGuard, modals, room calculator cards, shopping list)
        ├── lib/ (api.ts, basePath.ts, format.ts)
        └── types/ (domain.ts)
```

## Database Models
1. `users`: `id` (UUID), `email` (unique), `full_name`, `hashed_password`, `role` (`admin`|`user`), `is_active`, `totp_secret`, `totp_enabled`, `created_at`, `updated_at`.
2. `password_reset_tokens`: `id` (UUID), `user_id` (FK), `token_hash` (unique), `expires_at`, `used_at`, `created_at`.
3. `system_settings`: `key` (PK), `value` (JSONB/Text), `updated_at` (stores SMTP config).
4. `projects` (Obras): `id` (UUID), `owner_id` (FK users), `name`, `usage_type` (`RESIDENCIAL`|`COMERCIAL`|`REFORMA`), `notes`, `technical_responsible`, `art_rrt_number`, `permit_number`, `address`, `created_at`, `updated_at`.
5. `rooms` (Cômodos/Superfícies): `id` (UUID), `project_id` (FK projects, cascade delete), `name`, `surface_type` (`AMBIENTE`|`MURO`), `width_m`, `length_m`, `ceiling_height_m`, `openings_area_m2`, `masonry_config` (JSON), `plaster_config` (JSON), `tiling_config` (JSON), `painting_config` (JSON), `created_at`, `updated_at`.

## API Routes
- `GET /health` — Backend healthcheck (HTTP 200 JSON)
- `POST /api/auth/login`, `POST /api/auth/verify-2fa`, `POST /api/auth/logout`, `GET /api/auth/me`
- `POST /api/auth/change-password`, `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`
- `POST /api/auth/2fa/setup`, `POST /api/auth/2fa/enable`, `POST /api/auth/2fa/disable`
- `GET/POST /api/users`, `PATCH/DELETE /api/users/{id}`, `POST /api/users/{id}/reset-password` (Admin)
- `GET/PUT /api/settings/smtp`, `POST /api/settings/smtp/test` (Admin)
- `GET /api/templates`, `POST /api/templates/{slug}/clone`
- `GET/POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}`
- `GET/POST /api/projects/{id}/rooms`, `PUT/DELETE /api/projects/{id}/rooms/{room_id}`
- `GET /api/projects/{id}/shopping-list` (with `?loss_override_pct=`)
- `GET /api/projects/{id}/export/csv` & `GET /api/projects/{id}/export/pdf`

## Frontend Screens
1. `/login` — Email/password + 2FA TOTP step (clears credentials on unmount).
2. `/recuperar-senha` & `/redefinir-senha` — SMTP password recovery flow.
3. `/obras` — Dashboard of user projects, "Nova obra" modal, and "Usar modelo" (3 ready-to-clone templates).
4. `/obras/[id]` — Project workspace: Technical header editor, Cômodos/Superfícies CRUD with 4 configurable calculation modules, and Consolidated Shopping List tab with live loss % slider + CSV/PDF downloads.
5. `/conta` — Profile info, change password, and 2FA (TOTP) setup/enable/disable.
6. `/configuracoes` — Admin user management CRUD + SMTP configuration & test email.

## Task Breakdown
- [x] **T1** (`project-planner` + `design-spec`): Create `calc-materiais-mvp.md` and `DESIGN.md`. → Verify: Files exist in root.
- [x] **T2** (`database-architect` + `backend-specialist`): Implement FastAPI core, SQLAlchemy models, Alembic initial migration, Redis session store, Auth/2FA/SMTP/Users routes. → Verify: Imports & schema valid.
- [x] **T3** (`backend-specialist`): Implement isolated `calculator.py`, `aggregator.py`, `templates.py`, `exporter.py` (CSV + ReportLab PDF with ABNT footer), and Projects/Rooms routes. → Verify: All calculation endpoints functional.
- [x] **T4** (`test-engineer`): Write `pytest` suite covering all 4 calculator modules, edge cases, aggregator, and API auth/CRUD/export flows. → Verify: `pytest` passes 100% (29/29 passed).
- [x] **T5** (`frontend-specialist`): Build Next.js App Router frontend strictly following `DESIGN.md`, `BASE_PATH` helper, Router Cache guardrails, and all 6 screens. → Verify: `npm run build`, `npx tsc --noEmit`, `npm run lint` (0 warnings).
- [x] **T6** (`devops-engineer`): Create Dockerfiles, `.dockerignore`, `docker-compose.yml`, `docker-compose.ghcr.yml`, Nginx 1.27 config, GitHub Actions GHCR workflow, `setup.sh`, `scripts/reset_password.sh`, and `README.md`. → Verify: Shell syntax & compose config checks passed.
- [x] **T7** (`verify-changes` + `code-review-checklist`): Run backend tests, frontend lint/type/build, AG Kit verification scripts, and code review audit. → Verify: All checks green.

## Phase X: Final Verification
- [x] Backend `pytest` passing (29/29 passed on Python 3.12)
- [x] Frontend `npx tsc --noEmit` passing
- [x] Frontend `npm run lint` passing (0 warnings, `--max-warnings=0`)
- [x] Frontend `npm run build` passing (standalone & `BASE_PATH=/materiais`)
- [x] `bash -n setup.sh scripts/reset_password.sh` & `sh -n infra/nginx/entrypoint.sh` passing
- [x] Security & UX checks completed (`security_scan.py` = 0 findings, Purple Ban = 0 violations, `.dockerignore` excludes `.agents/` & `.ag-kit-backups/`, `.gitignore` does NOT include them)

## ✅ PHASE X COMPLETE
- Backend Tests (`pytest -v`): ✅ 29/29 Pass (Python 3.12)
- TypeScript (`tsc --noEmit`): ✅ Pass
- ESLint (`next lint --max-warnings=0`): ✅ Pass (0 warnings)
- Build (`next build` standalone + `BASE_PATH=/materiais`): ✅ Success
- Security Scan (`security_scan.py`): ✅ 0 findings (SECURE)
- Docker Compose & Shell scripts validation: ✅ Pass
- Date: 2026-12-23
