# Celias AI

**Compliance and governance infrastructure for healthcare AI vendors.**

Celias helps healthcare AI companies navigate US regulatory obligations — surfacing what the law requires, autocompleting hospital security questionnaires, generating audit-ready artifacts, and maintaining a tamper-evident record of every compliance decision.

> ⚠️ **V0 Status.** All regulatory content in this codebase is AI-drafted and pending outside counsel review. Nothing here constitutes legal advice. Do not rely on regulatory interpretations before attorney sign-off.

---

## What it does

| Module | Description |
|---|---|
| **Living Regulatory Map** | 16 records across 11 US states + 5 federal frameworks (HIPAA, FDA SaMD, ONC HTI-1, FTC Section 5, NY DFS). Versioned and hash-comparable. |
| **Posture Engine** | Four-dimensional compliance matcher: jurisdiction × vendor type × data type × care setting. Severity scoring, gap detection, marketing-claim flagging. |
| **Disclosure Library** | 8 state-specific disclosure templates with strict placeholder substitution and render-error-on-missing enforcement. |
| **Questionnaire Autocomplete** | 20 canonical hospital security questions answered automatically from a compliance profile, with confidence scoring. |
| **Change Alerts** | Diff engine that watches for regulatory updates and runs per-customer impact analysis. |
| **Audit Log** | Append-only, hash-chained, per-tenant log with signed export bundles for regulator delivery. |
| **Artifact Factory** | CHAI-aligned model cards, bias subgroup reports, and board-ready posture summaries. |
| **Governance Pack** | Single hospital-ready bundle: posture summary + model card + questionnaire + audit capability + subprocessors. |
| **Hospital Evaluator** | Committee scoring engine: approve / conditional / decline with cross-vendor comparison matrix. |

---

## Architecture

```
celias-ai/
├── src/              # Core Python engine modules
│   ├── models.py     # Pydantic data models
│   ├── loader.py     # Record loading + validation
│   ├── query.py      # Query engine
│   ├── posture.py    # Posture Engine
│   ├── disclosure.py # Disclosure Library
│   ├── questionnaire.py
│   ├── audit_log.py  # Hash-chained audit log
│   ├── artifacts.py  # Artifact Factory
│   └── governance.py # Governance Pack + Hospital Evaluator
│
├── backend/          # FastAPI production skeleton (Phase A ready)
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── auth/     # Auth0 + RBAC
│       └── routers/  # 8 route files (posture, library, questionnaire, alerts, audit, artifacts, profiles, admin)
│
├── sdk/              # TypeScript disclosure SDK (@celias/sdk)
│   ├── src/          # CJS + ESM + types build
│   └── package.json
│
├── schema/           # Canonical data schemas (markdown, reviewable)
│   ├── regulation_record.md
│   ├── customer_profile.md
│   ├── disclosure_template.md
│   └── ...
│
└── docs/             # Architecture and operational documentation
    ├── architecture.md
    ├── auth.md
    ├── database.md
    ├── deployment.md
    └── security_whitepaper.md
```

---

## Tech stack

- **Backend:** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy
- **SDK:** TypeScript, CJS + ESM + type declarations
- **Database:** PostgreSQL with row-level security (multi-tenant)
- **Auth:** Auth0, scoped API keys, RBAC
- **Infrastructure:** AWS multi-AZ (ECS Fargate + RDS), KMS encryption
- **UI:** Streamlit V0 → React (Phase A migration)

---

## Production architecture

The `backend/` directory is a **skeleton** — routers, models, and dependency wiring without a running deployment. The V0 Streamlit app and Python CLIs are the live product surface.

When Phase A begins:
1. Route bodies connect to the engine modules in `src/`
2. SQLAlchemy models mirror `docs/database.md`
3. Auth0 middleware enforces per-org RLS context

See [`docs/architecture.md`](docs/architecture.md) and [`docs/deployment.md`](docs/deployment.md) for the full production plan.

---

## Regulatory coverage

Priority jurisdictions per V1 spec: **US Federal · CA · NY · TX · IL · NV · UT · FL · MA · WA · NJ**

Federal frameworks: HIPAA/HITECH, FDA SaMD/PCCP, ONC HTI-1, FTC Section 5, NY DFS

> All records are currently `pending-outside-counsel`. The May 2026 counsel engagement is the validation gate. Records flip to `outside-counsel-reviewed` only when a licensed healthcare regulatory attorney signs off on them — the schema structurally enforces this.

---

## SDK usage

```typescript
import { Celias } from "@celias/sdk";

const celias = new Celias({
  tenant: "st-marys-cardiology",
  governance: { committee: "on", audit: "per-encounter" },
  ehr: { vendor: "epic", writeBack: true }
});

const posture = await celias.runPosture({
  jurisdictions: ["CA", "NY", "IL"],
  vendorType: "clinical-decision-support"
});

posture.on("gap",   (g) => queue.flag(g));
posture.on("alert", (a) => counsel.notify(a));

await posture.seal(); // audit sealed, report ready.
```

---

## Status

| Layer | Status |
|---|---|
| V1 engine modules (5) | ✅ Complete — 150+ automated checks pass |
| V2 modules (SDK, audit log, artifacts) | ✅ Complete |
| V3 governance pack + hospital evaluator | ✅ Complete |
| 12-profile soak test | ✅ Pass |
| Outside counsel review | 🔄 Scheduled — May 2026 |
| Production deployment | 📋 Post-validation (Phase A) |
| SOC 2 / HITRUST | 📋 Month 12 roadmap |

---

## Compliance posture

Every output from Celias carries the standard carveout: **obligation surfacing, not legal advice.** Outside counsel must approve interpretations before customers rely on them. The schema enforces this structurally via `requires_counsel_review` and `counsel_review_status` fields on every record.

---

*Built by [Sanjeet](https://github.com/SanjeetPersonal) · Developer in Health-tech*
