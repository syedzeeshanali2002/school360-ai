# Architecture

## Overview

School360 AI is a multi-tenant SaaS. A single deployment serves many schools while enforcing strict data isolation. The system is split into a stateless next-generation frontend, a stateless FastAPI API, PostgreSQL as the source of truth, Redis for caching/queues/rate limits, and Celery workers for asynchronous messaging and scheduled work.

```
Browser (Next.js)
        │  JWT access token + HttpOnly refresh cookie
        ▼
FastAPI API ────────────── PostgreSQL
   │      │                 (tenants, finance, students)
   │      └── Redis ─────── Celery worker + beat
   │                           │
   └── Provider adapters ──────┴── WhatsApp / Razorpay / OpenAI / SMTP / S3
```

## Tenancy and authorization

Every tenant-owned row carries a `tenant_id`; branch and academic-year scoping is applied where applicable. Requests resolve a `TenantScope` from the authenticated user:

- Regular users are bound to their tenant.
- Super admins choose a tenant with the `X-Tenant-ID` header; without it they receive `403 tenant_required`.

Permissions are declared in `app/core/permissions.py` and checked per endpoint. Role codes are fixed: `super_admin`, `school_owner`, `principal`, `accountant`, `admissions_manager`, `marketing_manager`, `teacher`, `parent`.

## Authentication

- Passwords use Argon2id.
- Access tokens are HS256 JWTs with a short TTL.
- Refresh tokens are random secrets, stored only as SHA-256 hashes, rotated on every refresh, and delivered in an HttpOnly cookie scoped to the refresh endpoint.
- Origin validation protects cookie-based refresh and logout. The frontend performs single-flight refresh on 401 and keeps the access token in memory only.

## Backend modules

| Area | Key files |
| --- | --- |
| Configuration | `app/core/config.py` |
| Security and RBAC | `app/core/security.py`, `permissions.py`, `deps.py` |
| Tenancy models | `app/models/tenant.py`, `student.py`, `user.py` |
| Fees | `app/services/fee_service.py`, `app/models/fee.py` |
| Payments | `app/services/payment_service.py`, `app/models/payment.py` |
| Accounting | `app/services/accounting_service.py`, `app/models/finance.py` |
| Analytics | `app/services/analytics_service.py` |
| Notifications | `app/services/notification_service.py`, `notification.py` |
| AI assistant and marketing | `app/services/ai_service.py`, `app/models/marketing.py` |
| Reports | `app/services/report_service.py` |
| Onboarding and seed | `app/services/onboarding_service.py`, `seed_service.py` |
| Background jobs | `app/tasks/celery_app.py`, `app/tasks/reminders.py` |

## Data model

High-level entities:

- **Tenant**: school, branch, academic year, school class.
- **People**: user, role, student, parent, student-parent association.
- **Fees**: fee component, fee structure and items, assignment, installment, payment allocation.
- **Money**: payment, refund, expense, revenue, category, journal entry, journal line.
- **Messaging**: WhatsApp template, reminder rule, notification log.
- **Marketing**: campaign, lead, AI artifact.
- **Audit**: audit log entries for sensitive actions.

### Fee immutability

When a fee structure is assigned, the structure and its items are copied into `structure_snapshot` on the assignment. Installments are generated from that snapshot. Later edits to the live structure therefore cannot rewrite historical obligations.

### Money handling

All amounts are `Decimal` values persisted as `NUMERIC(14,2)`. Helpers in `app/utils/money.py` normalize values and produce string outputs. Payments are allocated oldest-first by default; explicit allocation is validated against the outstanding balance and overpayment is rejected. Idempotency keys prevent duplicate payment posting.

## Financial consistency

- Payment creation, allocation, refund, and ledger updates run in transactions.
- Expenses, revenue, and journal entries update the chart of accounts through the accounting service.
- Dashboard and chart aggregates are computed in SQL from the same tenant-scoped tables; nothing is hardcoded.
- Historical reports read stored facts rather than recalculating from mutable configuration.

## AI design

The AI financial assistant does not execute model-generated SQL. A question is classified into a supported intent, authorized analytics are computed with tenant scoping, and only those aggregates are sent to the model for narration. Responses include the intent, structured data, provider name, and suggested follow-ups.

Marketing generation (copy and posters) creates an AI artifact that must be explicitly approved by a human before it can be used. Generation and approval are separate, audited actions.

## Background processing

Celery uses Redis DB 1 as broker and DB 2 for results. Beat schedules daily reminder queueing, quarter-hourly notification dispatch, nightly overdue marking, and hourly AI snapshot refresh. Workers are idempotent where possible and acknowledge tasks late.

## Provider adapters

`app/integrations/` contains adapters for WhatsApp, payments, AI, email, and storage. Each adapter has a mock implementation selected by configuration, which keeps local development and tests free of external dependencies while production uses the same service interfaces.

## Frontend architecture

- App Router with route groups `(auth)` and `(app)`.
- Server layouts enforce auth bootstrap and workspace availability.
- TanStack Query owns server state; React Hook Form and Zod own forms.
- Access tokens live in memory; refresh happens through the HttpOnly cookie.
- Workspace context cascades school → branch → academic year → classes and derives defaults without effect-driven resets.
- Charts render only after mount to avoid SSR/hydration mismatches with Recharts.
- Generated assets are served by the backend under `/storage` in local mode.

## API conventions

- Base path: `/api/v1`.
- Errors use `{ detail, code }`, with validation details in `errors`.
- Lists are paginated as `{ items, total, page, page_size, pages }`.
- Monetary values in payloads are decimal strings.
- Request IDs are echoed in `X-Request-ID`; security headers are added globally.

## Security checklist

- Rotate `SECRET_KEY` per environment.
- Set `COOKIE_SECURE=true` and use HTTPS in production.
- Keep provider webhook secrets configured; webhooks fail closed outside mock mode.
- Disable default seeding in production and replace the bootstrap password.
- Restrict CORS to the deployed frontend origin.
- Store uploaded/generated assets in private S3 buckets with signed access in production.
- Back up PostgreSQL and test restores regularly.

## Scaling

- API and workers are stateless and horizontally scalable.
- Run exactly one beat scheduler.
- Use connection pooling and a managed PostgreSQL tier for larger tenants.
- Offload report generation and reminder dispatch to Celery as volume grows.
- Add read replicas for analytics if dashboards become read-heavy.
