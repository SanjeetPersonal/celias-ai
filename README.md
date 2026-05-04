# Celias AI

Celias AI
Compliance and governance infrastructure for healthcare AI vendors

Celias is a system I built to solve a very real problem: healthcare AI companies are moving fast, but regulation isn’t optional—and it’s not simple. Teams are forced to interpret fragmented laws, respond to long hospital security questionnaires, and produce audit-ready documentation, often without clear guidance or consistency.

Celias exists to make that process structured, transparent, and repeatable.

Instead of treating compliance as a last-minute checklist, it turns it into a continuous system—one that helps companies understand what regulations actually apply to them, where they fall short, and how to document their decisions in a way that holds up under scrutiny.

Important: Celias does not provide legal advice. All regulatory interpretations must be reviewed and approved by qualified legal counsel before being relied upon.

Why I built this
While looking at the healthcare AI space, one thing stood out: companies weren’t failing because they lacked good models—they were struggling because they couldn’t clearly explain, justify, or prove their compliance.

Every hospital asks different questions. Every state has different rules. Federal frameworks overlap. And most teams end up rebuilding the same documents over and over again.

I built Celias to:

Reduce ambiguity around regulatory obligations

Eliminate repetitive compliance work

Create a consistent, auditable record of decisions

Help both vendors and hospitals trust the same source of truth

The goal isn’t just speed—it’s confidence. When a company says they’re compliant, there should be evidence behind it.

What it does
Celias is made up of several systems that work together:

Living Regulatory Map
Tracks federal and state-level healthcare AI regulations in a structured format. Each rule is versioned, comparable over time, and designed to be reviewed by legal counsel.

Posture Engine
Matches a company’s setup (where they operate, what they build, what data they use) against regulatory requirements. It identifies gaps, flags risks, and highlights claims that may not hold up legally.

Disclosure Library
Provides structured templates for required disclosures, ensuring nothing is left incomplete. If required information is missing, the system won’t generate the output.

Questionnaire Autocomplete
Automatically answers common hospital security and compliance questionnaires using a company’s profile, reducing hours of manual work.

Change Alerts
Monitors regulatory updates and shows how changes impact each customer, instead of leaving teams to figure it out manually.

Audit Log
Maintains a tamper-evident record of every compliance-related action and decision, making it easier to demonstrate accountability during audits.

Artifact Factory
Generates standardized outputs like model cards, bias reports, and executive summaries aligned with emerging healthcare AI expectations.

Governance Pack
Bundles everything a hospital needs into one package: compliance posture, documentation, disclosures, and audit capabilities.

Hospital Evaluator
Simulates how a hospital review committee might assess a vendor, helping teams understand how they’ll be judged before submission.

How it can be used
Celias is designed for both sides of the healthcare AI ecosystem:

For AI vendors
It acts as a compliance co-pilot—helping teams prepare for hospital reviews, understand regulatory exposure, and generate required documentation without starting from scratch every time.

For hospitals and evaluators
It provides a standardized way to compare vendors, review compliance posture, and make decisions with clearer evidence.

For internal governance
Teams can track decisions over time, justify changes, and maintain a defensible record if regulators or partners ask questions later.

Architecture overview
The system is split into three main layers:

Core engine (src/)
Handles regulatory logic, posture analysis, document generation, and audit tracking.

Backend (backend/)
A FastAPI-based structure that will support production deployment, authentication, and multi-tenant access.

SDK (sdk/)
A TypeScript interface that allows integration into external systems like EHRs or internal tooling.

Supporting this are structured schemas (for consistency and reviewability) and documentation covering deployment, security, and system design.

Tech stack
Python (FastAPI, Pydantic, SQLAlchemy)

TypeScript SDK (CJS + ESM)

PostgreSQL with row-level security

Auth0 for authentication and role-based access

AWS (ECS Fargate, RDS, KMS)

Streamlit (current interface), with planned React migration

Current status
The core system is fully functional, with engine modules, SDK, and governance tools implemented and tested across multiple simulated profiles.

The next major step is external validation:

Regulatory records are pending review by healthcare legal counsel (scheduled May 2026)

Production deployment will follow after validation

Longer-term goals include SOC 2 and HITRUST certification

Compliance philosophy
Celias is built around a simple principle: surface obligations, don’t replace legal judgment.

Every output is explicitly marked as requiring legal review. The system enforces this structurally, ensuring nothing is treated as finalized compliance without proper sign-off.

Built by Sanjeet Jayaseelan
Health-tech developer focused on making complex systems understandable and usable

Do you want this to feel more like a startup pitch (investor-facing) or a technical GitHub README (developer-facing)?

**Compliance and governance infrastructure for healthcare AI vendors.**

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
| V1 engine modules (5) |  Complete — 150+ automated checks pass |
| V2 modules (SDK, audit log, artifacts) |  Complete |
| V3 governance pack + hospital evaluator |  Complete |
| 12-profile soak test |  Pass |
| Outside counsel review |  Scheduled — May 2026 |
| Production deployment |  Post-validation (Phase A) |
| SOC 2 / HITRUST |  Month 12 roadmap |

---

## Compliance posture

Every output from Celias carries the standard carveout: **obligation surfacing, not legal advice.** Outside counsel must approve interpretations before customers rely on them. The schema enforces this structurally via `requires_counsel_review` and `counsel_review_status` fields on every record.

---

*Built by [Sanjeet](https://github.com/SanjeetPersonal) · Developer in Health-tech*
