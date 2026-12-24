<<<<<<< HEAD
# School360 AI

Multi-tenant school management, finance, fee collection, WhatsApp reminders, and AI marketing platform.

School360 AI gives every school an isolated workspace for students, fees, payments, expenses, accounting, messaging, and an AI financial assistant. The platform is built with a FastAPI backend, a Next.js dashboard, PostgreSQL, Redis, Celery, and pluggable WhatsApp, payment, email, AI, and storage providers.

## Feature highlights

- **Multi-tenant workspaces** with school, branch, and academic-year scoping plus role-based access control.
- **Students and guardians** with admissions numbers, class placement, status tracking, and per-student ledger.
- **Fee management** with fee components, structures, installment plans, assignments, immutable structure snapshots, and overdue tracking.
- **Payments** with manual recording, allocation oldest-first or to specific installments, duplicate-safe idempotency keys, refunds, PDF receipts, and Razorpay webhooks.
- **Accounting** with income/expense categories, expenses, other revenue, journal entries, and an operating surplus view.
- **Dashboards and reports** for collections, outstanding fees, branch performance, class collection, payment methods, CSV/XLSX/PDF exports.
- **WhatsApp reminders** with templates, rules, scheduled queueing, delivery logs, and verified webhooks.
- **AI financial assistant** that answers questions from grounded analytics only, never with unrestricted SQL.
- **AI marketing studio** for campaign content and posters with mandatory human approval before publishing.
- **Team and settings** for users, roles, academic years, classes, branches, and integration status.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS v4, TanStack Query, React Hook Form, Zod, Recharts, Lucide |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, PyJWT, Argon2 |
| Data | PostgreSQL 16, Redis 7 |
| Background jobs | Celery worker + Celery beat |
| Integrations | Meta WhatsApp Cloud API, Razorpay, OpenAI, SMTP, S3/local storage |

## Repository layout

```
school360-ai/
├── backend/           FastAPI application, models, services, API, migrations, tests
├── frontend/          Next.js dashboard
├── workers/           Reserved for standalone worker entrypoints
├── infrastructure/    Reserved for deployment assets
├── docs/              Architecture, roadmap, and operational docs
├── docker-compose.yml Local full-stack stack
└── .env.example       Compose environment template
```

## Quick start with Docker

1. Copy the environment template and set a strong secret:

   ```bash
   cp .env.example .env
   ```

   At minimum change `SECRET_KEY`, database credentials, and the seeded super admin password. In production also set `ENVIRONMENT=production`, `COOKIE_SECURE=true`, and `SEED_ON_START=false` after the first admin is created.

2. Build and start the stack:

   ```bash
   docker compose up --build
   ```

3. Open the dashboard at <http://localhost:3000> and the API docs at <http://localhost:8000/docs>.

The backend container runs `alembic upgrade head` and seeds roles plus a super admin on first start:

- Email: `superadmin@school360.ai`
- Password: `SuperAdmin123!` (change this before exposing the stack)

### Local development without Docker

Prerequisites: Python 3.12+, Node.js 22+, PostgreSQL 16+, Redis 7+.

```bash
# Backend
cd backend
python -m venv ../.venv
../.venv/bin/pip install -r requirements-dev.txt
cp ../.env.example ../.env   # edit DATABASE_URL, REDIS_URL, and SECRET_KEY
../.venv/bin/alembic upgrade head
../.venv/bin/python -m app.scripts.seed
../.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
echo 'NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1' > .env.local
npm run dev
```

By default the backend uses mock WhatsApp, payment, AI, console email, and local storage providers, so no third-party credentials are required for development.

## Configuration

Backend settings are loaded from environment variables or `.env` (see `backend/app/core/config.py`). Important groups:

| Variable | Purpose |
| --- | --- |
| `ENVIRONMENT` | `development`, `staging`, `production`, or `test` |
| `DATABASE_URL` | SQLAlchemy PostgreSQL URL, e.g. `postgresql+psycopg://user:pass@host:5432/school360` |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis endpoints |
| `SECRET_KEY` | JWT signing key; must be strong outside development |
| `BACKEND_CORS_ORIGINS` | JSON list or comma-separated allowed origins |
| `COOKIE_SECURE`, `COOKIE_DOMAIN` | Refresh-cookie settings |
| `WHATSAPP_PROVIDER` | `mock` or `meta`; `meta` requires phone ID, token, verify token, and app secret |
| `PAYMENT_PROVIDER` | `mock` or `razorpay`; Razorpay requires key ID, secret, and webhook secret |
| `AI_PROVIDER` | `mock` or `openai`; OpenAI requires `OPENAI_API_KEY` |
| `EMAIL_PROVIDER` | `console` or `smtp` |
| `STORAGE_PROVIDER` | `local` or `s3` |
| `SENTRY_DSN` | Optional error reporting |

The frontend needs `NEXT_PUBLIC_API_URL` at build time. For Docker it is passed as a build argument.

## Authentication and security

- Access tokens are short-lived JWTs held in memory by the browser only.
- Refresh tokens are rotating, SHA-256 hashed in the database, and stored in an HttpOnly cookie.
- `/auth/refresh` and `/auth/logout` enforce an Origin check.
- Tenant scope and permissions are enforced server-side on every request. Super admins must supply `X-Tenant-ID` when acting on a tenant.
- WhatsApp and Razorpay webhooks verify signatures; unsigned webhooks are rejected outside mock mode.
- Fee structures store an immutable snapshot so historical invoices do not change after edits.
- All monetary values use `Decimal` and PostgreSQL `NUMERIC(14,2)`.
- AI answers are generated from pre-aggregated, authorized analytics rather than arbitrary SQL.

## Testing

```bash
cd backend
TEST_DATABASE_URL=postgresql+psycopg://school360:school360@localhost:5432/school360_test \
  ../.venv/bin/pytest
```

The suite covers authentication, tenant isolation, fees, payments, accounting, webhooks, reminders, AI/marketing, and reports. Tests create and drop the schema in the configured test database and refuse to run against a database whose name does not include `test`.

Frontend checks:

```bash
cd frontend
npm run lint
npm run typecheck
npm run build
```

## API overview

The OpenAPI schema is served at `/openapi.json`, with interactive docs at `/docs` and `/redoc`.

Core route groups under `/api/v1`:

- `auth`, `users`, `roles`
- `schools`, `branches`, `academic-years`, `classes`
- `students`
- `fee-components`, `fee-structures`, `fee-assignments`
- `payments`, `expenses`, `revenue`, `journal-entries`
- `dashboard`
- `reminders`
- `ai`
- `marketing`
- `reports`

Paginated lists return `{ items, total, page, page_size, pages }`.

## Background jobs

Celery beat schedules:

- Queue daily fee reminders
- Dispatch queued WhatsApp notifications every 15 minutes
- Mark overdue installments
- Refresh AI financial snapshots hourly

## Production notes

- Run migrations once per deploy (`RUN_MIGRATIONS=true`) and disable the default seed (`SEED_ON_START=false`).
- Terminate TLS at a reverse proxy and set `COOKIE_SECURE=true`.
- Use a managed PostgreSQL and Redis instance for production, and an S3 bucket for generated receipts, posters, and exports.
- Set strong provider credentials and webhook secrets. Never commit `.env` files.
- Scale API and Celery worker replicas independently; run exactly one Celery beat instance.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/ROADMAP.md](docs/ROADMAP.md) for more detail.
=======
# school360
>>>>>>> 1042c5944c53383acf7cd3cbfc3e0ad41b8c04ee
