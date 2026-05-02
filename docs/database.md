# Celias AI — Database Schema and Migration Plan

This document covers the production data layer: the relational schema mirroring today's JSON files, multi-tenant isolation, the migration path from disk-JSON to PostgreSQL, and versioning of regulatory content.

## Database choice

**PostgreSQL 16 on RDS Multi-AZ.** Reasoning:

- Mature row-level security (RLS) — the cleanest implementation of multi-tenant isolation Celias has access to without maintaining per-tenant schemas.
- Native JSONB columns let us preserve the existing JSON structure for regulation records and disclosure templates without forcing a heavy normalization pass on day one.
- pgvector extension is available if we want to add semantic search over the regulatory map later.
- Aurora is overkill at our scale; vanilla RDS with Multi-AZ gives us HA, automated backups, and PITR for substantially less.

## Schema overview

Tables fall into four groups:

**Tenancy and identity** — `organizations`, `users`, `org_memberships`, `api_keys`. Every other tenant-scoped table carries `org_id` and is gated by row-level security.

**Catalog (Celias-managed, not tenant-scoped)** — `regulation_records`, `disclosure_templates`, `questionnaire_questions`, `regulation_pending_updates`. These hold the regulatory map content; one global copy serves all tenants. Updates flow through a versioned content workflow operated by the Celias regulatory analyst team.

**Customer state (tenant-scoped)** — `customer_profiles`, `posture_runs`, `posture_run_matches`, `questionnaire_drafts`, `change_alerts_seen`, `audit_log_entries`.

**Operational** — `audit_log_chain_metadata` (per-customer chain head pointers), `webhook_deliveries`, `background_jobs`.

## Tenancy model

Each customer organization is a row in `organizations`. Every tenant-scoped table includes `org_id UUID NOT NULL REFERENCES organizations(id)` and has a row-level security policy enforcing `org_id = current_setting('celias.current_org_id')::UUID`.

The backend sets `SET LOCAL celias.current_org_id = '<uuid>'` at the start of every request transaction after auth resolves the user's organization. Forgetting to set it makes RLS deny every read — fail-closed by design.

Two reads bypass RLS by querying the catalog tables (regulation records, disclosure templates, questionnaire questions). Those are intentionally non-tenant-scoped. RLS policies on those tables permit `SELECT` to all authenticated roles.

## Migration plan: JSON-on-disk → Postgres

Three phases; each one is independently shippable.

### Phase A — Backend extracts JSON parsing, no DB yet

The FastAPI backend reads from the same `/data/regulations/`, `/data/disclosures/`, `/data/questionnaire/`, `/data/profiles/` JSON files the V0 Streamlit app uses. The Python source modules (`src/loader.py`, `src/disclosure_loader.py`, etc.) move into the backend unchanged. This decouples UI from the engine without changing the storage layer. Two weeks.

### Phase B — One-shot migration to Postgres for catalog content

Migration script (`backend/scripts/migrate_to_postgres.py`):

1. Reads every JSON file in `/data/regulations/`, `/data/disclosures/`, `/data/questionnaire/`, `/data/regulations_pending/`.
2. Validates each through the existing pydantic models.
3. Inserts into the corresponding Postgres table. Schema in `docs/database/schema.sql`.
4. Runs the verification suite (`queries/_verify_posture.py`) against the DB-backed loaders to confirm parity.

The loader modules switch from file-reading to DB-reading behind the same interface (`load_all_lenient()` etc.). Customer-facing APIs are unaffected. Three weeks total including the DB-backed loader rewrite, repository tests, and Alembic migration scaffolding.

### Phase C — Tenant-scoped tables and customer state

`customer_profiles`, `posture_runs`, etc. move into Postgres with `org_id` and RLS policies attached. Customer profiles are uploaded via API instead of dropped on disk. Audit log chain heads tracked in DB so multiple worker instances can append safely. Two weeks plus security review.

## Versioning of regulatory content

The current schema already supports versioning via the `version` (semver) and `supersedes` (FK to prior record) fields on `regulation_records`. In Postgres:

- `regulation_records.id` is the primary key (string, e.g. `us-tx-traiga-001`).
- New versions get new IDs (`us-tx-traiga-002`) with `supersedes='us-tx-traiga-001'`.
- The active version is whichever record has `record_status='active'`. Constraint: at most one active record per `(jurisdiction, statute_short_name)` group; old versions get flipped to `record_status='superseded'` in the same transaction.
- The Change Alerts engine queries the chain by walking `supersedes` backward.

This avoids the SCD Type 2 complexity of having one logical record with multiple time-windowed rows. Each version is its own immutable row.

## Audit log table — special case

`audit_log_entries` is the most carefully-designed table:

- Append-only; no UPDATE or DELETE allowed at the database role level.
- `(org_id, sequence_number)` is unique — sequence numbers are monotone per tenant.
- `previous_entry_hash`, `payload_hash`, `entry_hash` columns persist the hash chain.
- Insert trigger validates that `previous_entry_hash` matches the prior row's `entry_hash` before allowing the insert. Tampering attempts fail at the DB layer, not just the application layer.
- Daily cron job exports new entries to S3 with Object Lock (compliance mode) for additional tamper-evidence.

The application's `AuditLog.append()` implementation maps directly onto a single `INSERT INTO audit_log_entries` call inside the request transaction.

## Backups and disaster recovery

- Automated RDS snapshots: daily, 35-day retention, encrypted at rest with KMS CMK.
- PITR enabled, restore-to-any-second within the 35-day window.
- Cross-region snapshot copy to us-west-2 for DR.
- Audit log archive bucket replicated cross-region with versioning + Object Lock.
- Monthly restore drill (see `docs/runbooks/restore-drill.md` — to be authored).

## What's NOT in the schema

- **No PHI** in any column ever. Patient/user references are salted hashes stored in `audit_log_entries.subject_ref`. The customer's PHI lives in their own systems.
- **No OAuth refresh tokens or API key plaintext** — all credentials hashed with argon2id.
- **No payment data** — Stripe holds all billing; Celias stores only the Stripe customer ID.
