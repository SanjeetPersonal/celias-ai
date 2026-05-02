# Celias AI — System Architecture (v0.1, V0/V1/V2 surface)

This document describes the *intended* production topology for Celias AI as the V0/V1/V2 surface comes online. Nothing here is deployed to a customer environment yet; this is the architecture target the deployment-ready code stubs in `/build/infra/` are written against.

## 1. What Celias is, in one paragraph

Celias AI is a regulatory-intelligence + compliance-workflow platform for healthcare AI vendors. Customers (primary ICP: ambient clinical scribe vendors) install the runtime SDK in their product; the SDK pulls jurisdiction-aware disclosures, fields hospital security questionnaires, generates CHAI-aligned model cards and bias reports, and writes a tamper-evident audit log of every model interaction. Behind the SDK, the Celias backend serves the Living Regulatory Map and propagates change alerts when a covered statute or rule moves.

## 2. Trust boundaries

Three boundaries the architecture has to respect:

1. **Customer ↔ Celias.** Customer products (the runtime SDK, web console, governance dashboards) talk to Celias backend over TLS. Celias never sees raw PHI; the SDK and Audit Log work with hashed subject references. The audit log payload field can carry summarized model inputs/outputs but full PHI lives in the customer's PHI store.
2. **Celias ↔ subprocessors.** Cloud infra (AWS), model providers, observability, and support tooling are all Business Associates under a BAA the moment any customer deployment touches PHI in any pathway. The vendor-check skill and `legal:vendor-check` are the gating mechanism for new subprocessors.
3. **Celias ↔ regulators / hospital governance.** The Audit Log export, Posture Summary, Model Card, and Bias Report are all designed to leave the system; their counsel-pending propagation is structurally enforced (`counsel_review_status: pending-outside-counsel` cannot be lifted without a real attorney name in `counsel_reviewer`).

## 3. Topology

```
                            ┌────────────────────────────┐
                            │  Customer product (vendor) │
                            │  ──────────────────────────│
                            │   Celias Disclosure SDK    │
                            │   (npm package, in-process)│
                            └──────────────┬─────────────┘
                                           │ TLS, REST + SDK fetches
                                           │ (no PHI on the wire)
                            ┌──────────────▼─────────────┐
                            │      Celias API gateway     │
                            │   (FastAPI behind ALB/WAF)  │
                            └──────────────┬─────────────┘
              ┌────────────────────────────┼─────────────────────────┐
              │                            │                         │
   ┌──────────▼─────────┐   ┌──────────────▼────────────┐   ┌────────▼───────────┐
   │ Living Regulatory  │   │  Posture / Disclosure /   │   │ Audit Log writer   │
   │   Map service      │   │  Questionnaire engines    │   │ (append-only,      │
   │  (read-mostly,     │   │  (stateless, horizontal-  │   │  per-customer      │
   │   versioned)       │   │  scaled)                  │   │  hash-chained)     │
   └──────────┬─────────┘   └──────────────┬────────────┘   └────────┬───────────┘
              │                            │                         │
   ┌──────────▼────────────────────────────▼─────────────────────────▼───────────┐
   │                     Postgres (RDS, Multi-AZ, encryption at rest)            │
   │  - regulations / disclosures / questions / customer_profiles                 │
   │  - audit_log_<customer_id> tables (one per tenant; row-level security)       │
   │  - alerts queue                                                              │
   └──────────────────────────────────────────────────────────────────────────────┘
                                           │
                            ┌──────────────▼─────────────┐
                            │       Subprocessors        │
                            │  - AWS (compute, storage)  │
                            │  - Model providers (BAA)   │
                            │  - Observability (BAA)     │
                            │  - Email (transactional)   │
                            └────────────────────────────┘
```

## 4. Data flows

### 4.1 SDK render (no PHI)

1. Vendor's product calls `library.renderForContext({ jurisdiction, vendorType, medium, variantName, values })` in process. The bundled snapshot is in package memory; no network call.
2. SDK returns rendered text + `counsel_review_status` + `disclaimer_text`.
3. Vendor SHOULD log a `disclosure_shown` event to its audit log via the Celias Audit SDK.

### 4.2 Audit log append

1. Vendor product calls `auditLog.append(eventType, actorId, actorRole, payload)` against the customer's per-tenant log.
2. The Audit Log service computes payload hash + entry hash, persists the row in `audit_log_<customer_id>` with a monotonically increasing sequence number, and returns the entry.
3. PHI never leaves the vendor environment in clear; subject_ref is a salted SHA-256 hash. The salt rotates per customer per epoch.

### 4.3 Regulatory update propagation

1. Celias internal team adds or updates a record under `data/regulations/_pending/`.
2. The Change Alerts engine compares pending vs. live, runs profile-affected detection, generates ChangeAlert objects.
3. Affected customers receive an email + in-console alert. Recommended actions are surfaced in the customer's posture view.
4. After legal/operational sign-off, the pending record is promoted to live and the snapshot regenerated.

### 4.4 Artifact generation

1. Customer requests a model card / bias report / posture summary from the console.
2. Backend pulls the customer profile + posture + customer-supplied PerformanceData, runs the Artifact Factory, returns Markdown.
3. Artifact carries pending-outside-counsel propagation; customer must engage counsel before relying on it for regulatory submission.

## 5. Module-to-runtime mapping

| Module (V1/V2) | Runtime location | Persistence |
|---|---|---|
| Living Regulatory Map | API service | Postgres |
| Posture Engine | API service (stateless) | — |
| Disclosure Library | API + bundled in SDK | Postgres + npm package |
| Questionnaire Autocomplete | API service | Postgres |
| Change Alerts | Worker (cron + queue) | Postgres |
| Disclosure SDK | Customer product (in-process) | npm |
| Audit Log | Audit Log service | Postgres (per-tenant tables) |
| Artifact Factory | API service | — (rendered on demand) |
| Streamlit V0 console | Internal tool | Reads from API |

V1 production web UI replaces the Streamlit V0 console with a React + FastAPI app.

## 6. Tenancy

Multi-tenant by row (Postgres RLS) for the regulatory data. Per-tenant isolation by table for the audit log — a tenant's audit log lives in `audit_log_<customer_id>` with row-level security further restricting access to that customer's authenticated principals. Audit logs are not cross-tenant queryable under any circumstances.

## 7. Identity and access

- Customer authentication: OIDC (Okta/Auth0 SSO supported for enterprise tier).
- Service-to-service: mTLS, short-lived JWT tokens.
- Audit-log write capability is restricted to scoped service accounts per customer; no human user has direct INSERT permission on `audit_log_<customer_id>`.
- Internal Celias admin access is logged separately in an admin audit log; admins cannot mutate customer audit logs.

## 8. PHI handling

- Celias does not knowingly store PHI in the regulatory data, profile data, or disclosure templates.
- The audit log can carry summarized payload (e.g., `{"output_summary": "soap note v1"}`) but raw PHI must live in the customer-managed PHI store.
- Subject references in the audit log are salted SHA-256 hashes; the salt rotates per epoch (default annually). Re-identification requires the salt, which is held by the customer.
- BAAs are required with every subprocessor that could touch PHI through any pathway. The vendor-check skill is the gating mechanism.

## 9. Compliance posture

- HIPAA Security Rule: addressable safeguards covered (access controls, audit controls via Audit Log, integrity controls via hash chain, transmission security via TLS 1.3).
- HIPAA Privacy Rule: minimum-necessary respected; de-identification via hashed subject references.
- State AI laws (TX TRAIGA, NV AB 406, UT AIPA, IL WOPR, CA AB 3030): surfaced via Posture Engine and Disclosure Library; counsel-pending on every output.
- ONC HTI-1: source attributes covered via the Model Card generator's structured fields.
- SOC 2 Type II is in-scope as a V2 deliverable; not yet attested.

## 10. Failure modes

- **Bundled snapshot drift.** SDK customers ship the snapshot at install time. New regulatory records released between SDK versions are NOT auto-propagated to the SDK; customers must upgrade. Mitigation: change-alerts email + in-console banner triggers SDK version-bump prompt.
- **Audit log corruption.** Detected by chain verification at every export. Recovery is forensic: identify the first invalid sequence, fork the chain, append an `event_type: "incident"` entry referencing the break.
- **Counsel-review-status drift.** Structurally enforced at the schema layer (`celias-bot+counsel` reviewer cannot mark a record `outside-counsel-reviewed`). Cannot be silently bypassed.
