# Celias AI — Production Backend

FastAPI application that serves the V1+V2 product surface to authenticated customer organizations. This replaces the V0 Streamlit single-process app with a multi-tenant REST API behind Auth0.

## Status

**Skeleton only.** This directory holds the production architecture as code stubs — routers, models, dependency wiring — without a running deployment. The V0 Streamlit app (`build/ui/streamlit_app.py`) and the existing CLIs (`build/queries/celias_*.py`) remain the live product surface today.

The skeleton serves three purposes:

1. **Concrete reference for the architecture docs** in `docs/architecture.md`, `docs/database.md`, `docs/auth.md`. Code is harder to bullshit than prose.
2. **Migration scaffold** — when Phase A of the migration plan begins, the engineer fills in the route bodies against the existing engine modules in `src/`.
3. **Counsel review surface** — outside counsel reviewing the architecture can read the routes and see exactly which actions surface PHI, which require BAA-signed orgs, and which carry counsel-pending propagation.

## Structure

```
backend/
├── README.md                    (this file)
├── pyproject.toml               (dependencies, packaging — to add in Phase A)
├── app/
│   ├── __init__.py
│   ├── main.py                  (FastAPI app instantiation)
│   ├── config.py                (Pydantic Settings — env vars, secrets refs)
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── middleware.py        (Auth0 token validation, org_id resolution, RLS context)
│   │   └── rbac.py              (role + scope enforcement decorators)
│   ├── db/
│   │   ├── __init__.py
│   │   ├── session.py           (SQLAlchemy session per request, RLS context setter)
│   │   └── models.py            (ORM models mirroring docs/database/schema.sql)
│   └── routers/
│       ├── __init__.py
│       ├── posture.py           (run + read posture reports)
│       ├── library.py           (find + render disclosure templates)
│       ├── questionnaire.py     (autocomplete questionnaires)
│       ├── alerts.py            (list + ack change alerts)
│       ├── audit.py             (append + verify + export audit log)
│       ├── artifacts.py         (generate model card / bias / posture summary)
│       ├── profiles.py          (CRUD on customer profiles)
│       └── admin.py             (org + user management; owner/admin only)
└── alembic/                     (DB migrations — to add in Phase B)
    └── versions/
```

## Running locally (after Phase A)

```bash
cd backend
uv pip install -e .
export DATABASE_URL=postgresql://localhost/celias_dev
export AUTH0_DOMAIN=celias-dev.auth0.com
export AUTH0_AUDIENCE=https://api.celiasai.local
uvicorn app.main:app --reload --port 8000
```

## API conventions

- **Versioning**: all routes prefixed with `/v1/`. Breaking changes require `/v2/`. No "latest" alias.
- **Request/response shapes**: pydantic models. Errors returned as RFC 7807 Problem Details JSON.
- **Authentication**: Bearer token (Auth0 JWT) for user-driven calls; `X-Celias-API-Key` header for service-to-service.
- **Tenancy**: `org_id` is resolved by the auth middleware, never accepted as a request parameter.
- **Idempotency**: `Idempotency-Key` header supported on all POST endpoints; replays return the original response.
- **Pagination**: cursor-based, never offset. `limit` capped at 200.

## Counsel-review propagation in the API

Every response that contains regulation records, disclosure templates, questionnaire questions, or generated artifacts includes a `counsel_review_status` field on each item. The backend never strips this field. A separate `X-Celias-Counsel-Review-Pending: true` header is set whenever ANY item in the response carries `pending-outside-counsel` status — customer code can check this header instead of walking every nested object.

## What's deliberately not in the skeleton

- **No business logic** — the routers are signature-only stubs that delegate to the existing `src/*` modules. Phase A of the migration is where the wiring happens.
- **No PHI in any route signature** — all PHI flows through the audit log and references hashed subject IDs.
- **No file uploads of regulatory content from customers** — customers don't upload regulation records; the catalog is Celias-managed. Customers upload only their CustomerProfile and (later) hospital questionnaire documents for autocompletion.
