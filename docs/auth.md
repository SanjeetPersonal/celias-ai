# Celias AI — Auth Model and Multi-Tenant Isolation

## Identity providers

The customer-facing auth surface uses **Auth0** (or Clerk; equivalent for our purposes). Reasoning:

- A two-person engineering team has no business writing password storage, MFA, SAML, OIDC federation, or session management from scratch.
- Auth0 holds a HIPAA BAA and SOC 2 Type II — covers the BAA flow-down and reduces our SOC 2 scope.
- Migrating off Auth0 in 12-18 months is a known cost; building it ourselves is an unknown cost.

Internal Celias staff auth is separate: **Google Workspace SSO** for the Celias team, with SCIM provisioning. AWS access via AWS SSO with named permission sets and time-bound elevation for production-touching roles.

## Authentication flow

1. Customer hits `app.celiasai.com` — the React app redirects unauthenticated users to Auth0 hosted login.
2. Auth0 authenticates the user (password + MFA, or SAML/OIDC for enterprise) and redirects back with an authorization code.
3. The backend exchanges the code for tokens, creates or updates the user row, resolves their `org_memberships`, and issues a Celias session cookie (HTTP-only, Secure, SameSite=Lax, 8-hour expiry).
4. Subsequent requests carry the session cookie. Backend resolves user → primary org → roles on every request.

For machine-to-machine access (the SDK, CI integrations, customer's own backend calling Celias), we issue **API keys** scoped per organization. Keys are 32 bytes of randomness, displayed once at creation, stored in the DB as argon2id hashes. Keys carry a scope list (e.g. `posture:read`, `disclosure:render`, `audit-log:append`); the backend enforces scopes on every request.

## Authorization model (RBAC)

Five roles per organization:

| Role | Capabilities |
|---|---|
| `owner` | Full org admin: invite users, change roles, manage billing, sign contracts. At least one required per org. |
| `admin` | Like owner but cannot delete the org or transfer ownership. |
| `compliance` | Read all posture, library, questionnaire, audit log, artifacts. Edit customer profiles. Cannot manage users. |
| `engineering` | Read posture and disclosures. Append to audit log. Generate artifacts. Cannot edit profiles or read raw audit log payloads. |
| `viewer` | Read-only. Posture summaries and rendered disclosures, no raw payloads. |

Scopes on API keys map onto these roles: a `compliance`-equivalent key can do everything a compliance user can do via the UI.

## Multi-tenant isolation

The trust model is: **every tenant-scoped row is fenced from every other tenant by Postgres row-level security**. Application code cannot accidentally leak data across tenants because the database itself refuses the read.

Implementation:

1. Auth middleware resolves the authenticated user's primary `org_id` and the granted role.
2. The middleware opens a request-scoped DB transaction and runs `SET LOCAL celias.current_org_id = '<uuid>'`.
3. Every tenant-scoped table has an RLS policy of the form `USING (org_id = current_setting('celias.current_org_id', true)::UUID)`.
4. If a developer forgets to set `celias.current_org_id`, RLS returns zero rows — fail-closed.
5. All endpoints exercise this with integration tests that assert tenant A cannot see tenant B's data even when given tenant B's `id` parameters.

The catalog tables (`regulation_records`, `disclosure_templates`, `questionnaire_questions`) are intentionally NOT tenant-scoped — every customer queries the same regulatory map. RLS is disabled on those.

## Service-to-service auth

The FastAPI backend talks to RDS, Redis, S3, Secrets Manager, and the worker pool over private subnets, authenticated by IAM role attached to the ECS task. No long-lived secrets in environment variables.

The worker pool runs as a separate ECS task family with its own IAM role. Different role, different audit trail, different blast radius.

## Session and token management

- **Session cookies**: HTTP-only, Secure, SameSite=Lax, 8-hour expiry, rotated on every privilege change.
- **CSRF protection**: double-submit cookie pattern for state-changing endpoints.
- **API keys**: no expiry by default (customers rotate manually); revocable from the org admin UI; revocation is immediate (no token caching).
- **Auth0 refresh tokens**: kept server-side only, never in cookies or localStorage. Used to refresh the Celias session before it expires.

## MFA and risk-based auth

- MFA required for all `owner` and `admin` roles. Recommended for `compliance`. Optional for `engineering` and `viewer`.
- Auth0 risk-based prompts for unusual logins (new device, new IP, impossible-travel) — adds MFA challenge regardless of role.
- For service accounts (API keys), IP allowlisting is available per key as a defense-in-depth control. Off by default.

## SCIM and enterprise SSO

- SAML 2.0 and OIDC supported via Auth0's Enterprise Connection feature; required for any enterprise customer.
- SCIM 2.0 for user provisioning/deprovisioning; required for any customer over ~50 seats.
- Domain-verified just-in-time provisioning: a user with an email at `@verified-customer-domain.com` is auto-provisioned into that org with the default role on first login.

## What's deliberately deferred

- **End-user (patient) auth** — Celias never authenticates patients; that's the customer's product surface.
- **Federated audit log** — V2 customers may want their audit log to ingest from multiple deployments under the same org. Designed but not built.
- **Customer-managed encryption keys (BYOK)** — V1.5; tied to the KMS architecture in `docs/architecture.md`.
- **Hardware token (FIDO2) MFA** — supported via Auth0 today, just not surfaced as a Celias-managed admin policy.
