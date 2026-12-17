# Roadmap

## Phase 1 — Foundation (complete)

- Monorepo scaffolding, configuration, Docker entrypoints.
- Multi-tenant data model, roles, permissions, tenant scoping.
- JWT access tokens, rotating refresh cookies, Argon2id passwords.
- Alembic baseline migration and seed script.
- Core students, guardians, schools, branches, academic years, and classes.

## Phase 2 — Finance (complete)

- Fee components, structures, installment generation, assignments.
- Immutable structure snapshots for historical accuracy.
- Manual payments, allocation, idempotency, refunds, PDF receipts.
- Expenses, other revenue, categories, journal entries, ledger.
- Dashboard summary and charts sourced from live tenant data.

## Phase 3 — Engagement and AI (complete)

- WhatsApp templates, reminder rules, scheduled dispatch, delivery logs.
- Verified WhatsApp webhook handling.
- AI financial assistant with grounded analytics and no free-form SQL.
- AI marketing content and posters with human approval workflow.
- Lead and campaign management.

## Phase 4 — Production readiness (in progress)

- Backend test suite and CI checks.
- Docker Compose stack for API, workers, beat, PostgreSQL, Redis, frontend.
- Deployment and architecture documentation.
- Hardening checklist for TLS, secrets, storage, and backups.
- Browser-level end-to-end test coverage.
- Production monitoring dashboards and alerting.
- Automated database backup/restore runbook.

## Phase 5 — Scale and depth

- Parent portal and teacher workflows.
- Online payment collection with Razorpay checkout and reconciliation.
- Multi-currency and per-branch chart of accounts.
- Custom report builder and scheduled report delivery.
- SMS and email channel expansion.
- Advanced AI forecasting for collections and cash flow.
- Audit log explorer and anomaly detection.
- Usage-based billing and subscription management for schools.

## Future considerations

- Data residency options for regulated markets.
- SSO/SAML for larger school groups.
- Mobile applications for parents and staff.
- Granular field-level permissions.
- Public API and webhooks for school ERP integrations.
