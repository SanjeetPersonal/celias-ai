# Celias AI — SOC 2 + HITRUST Compliance Roadmap

This is the path from V0 (single-process app, no formal compliance program) to **SOC 2 Type II + HITRUST CSF certified**, which is the bar enterprise hospital customers will require before signing.

## Why both certifications

**SOC 2 Type II** is table stakes for any healthcare AI vendor selling to hospitals or payers — it's the first checkbox on every procurement questionnaire. Type II (with a 6+ month observation window) is materially more credible than Type I and worth the wait.

**HITRUST CSF** is the de facto healthcare-industry standard. Some hospitals (notably Ascension, HCA, Kaiser) require HITRUST certification specifically; SOC 2 alone won't unlock those accounts. HITRUST also subsumes large swaths of HIPAA/HITECH evidence collection, so the marginal cost on top of SOC 2 is smaller than it looks.

Doing both is non-negotiable for a serious healthcare-AI compliance product. Doing both well takes 12-18 months from a standing start.

## Timeline overview

| Month | SOC 2 Type II | HITRUST CSF |
|---|---|---|
| 0-3 | Vendor selection (Vanta vs Drata), gap assessment | Read MyCSF, identify scope (e1 → r2 path) |
| 3-6 | Remediate gaps, write policies, deploy controls, hire fractional CISO | Begin control implementation, MyCSF subscription |
| 6-12 | **Observation window** — controls running in production | Continue evidence collection in parallel |
| 12 | Type II audit report issued | Validated assessment begins |
| 12-15 | (renewal observation begins) | Validated assessor visit |
| 15-18 | — | HITRUST i1 certification (interim, 1-year validity) |
| 18-24 | — | HITRUST r2 certification path (gold standard, 2-year) |

Aggressive but doable for a small team that doesn't get distracted.

## Vendor selection

For SOC 2: **Vanta or Drata.** Both are mature, both integrate with AWS, GitHub, Auth0, Datadog out of the box, both bundle policy templates that pass an auditor's bar. Vanta is slightly more polished for pre-Series-A startups; Drata has better customization for novel control sets. Pick one and don't relitigate.

Auditor: a Big Four firm is overkill (and 3-5x more expensive). Use a SOC 2 specialist firm — Insight Assurance, Sensiba, Prescient Assurance are all reputable at our stage. Budget $25-40k for the Type I and $40-75k for the Type II.

For HITRUST: HITRUST authorizes a fixed list of External Assessor firms — selection is from that list. Coalfire, Schellman, A-LIGN are the largest. Schellman is most healthcare-specialist. Budget $75-150k for the i1 path, more for r2.

## Control areas SOC 2 will assess

Five Trust Services Criteria:

- **Security** (mandatory): access controls, encryption, vulnerability management, incident response, network security.
- **Availability** (recommended for SaaS): uptime SLAs, DR, capacity management.
- **Confidentiality** (recommended for healthcare): data classification, encryption at rest/transit, secure deletion.
- **Processing integrity** (optional, lower priority): data quality, processing accuracy.
- **Privacy** (optional but increasingly expected): data subject rights, consent, data minimization.

Initial scope: **Security + Availability + Confidentiality**. Add Privacy at the next renewal cycle.

## What's already in place from the V0/V1 build

The architecture in `docs/architecture.md` and `docs/database.md` already addresses many SOC 2 and HITRUST controls:

- Encryption at rest (KMS) and in transit (TLS 1.2+) — Confidentiality.
- Multi-AZ Postgres with PITR — Availability.
- Tamper-evident audit log — Security + HITRUST audit logging requirements.
- IAM least-privilege via SSO + named permission sets — Security.
- Row-level multi-tenant isolation — Confidentiality.
- HIPAA business associate posture, BAAs with all subprocessors — HITRUST direct mapping.

What's NOT in place yet (gaps to close in months 0-6):

- Formal **policies** (information security, acceptable use, incident response, BCDR, vendor management, change management, access control, data classification). Both Vanta and Drata bundle templates; budget 2 weeks of fractional-CISO time to customize.
- **Vulnerability management** program: Snyk for code, Trivy for container images, automated dependency updates, scheduled penetration tests (annual minimum).
- **Background checks** on all employees handling production access — required by both SOC 2 and HITRUST.
- **Security awareness training** — KnowBe4 or similar, all employees, annual cadence.
- **Risk assessment** — formal annual risk assessment with a documented methodology.
- **Vendor risk management program** — already covered for new subprocessors via `legal:vendor-check`, but needs an annual re-assessment cycle.
- **BCP / DR testing** — quarterly tabletop exercises, annual full DR drill.
- **Change management** process — code review + CI gates exist; need formal change advisory documentation.

## Hiring

A fractional or full-time **CISO** is the highest-leverage compliance hire and should happen by month 3. Title is less important than the ability to own the audit relationship and the policy library.

A **compliance manager** to operate the program (evidence collection, vendor due diligence, training rollouts) by month 6. Vanta/Drata reduces but does not eliminate this role.

## HIPAA-specific obligations (not optional)

HIPAA compliance is a precondition for everything above — without it, no covered entity will sign a BAA, and without a BAA Celias cannot legally process PHI on a customer's behalf.

The HIPAA-specific work overlaps heavily with HITRUST and SOC 2, but has its own distinct artifacts:

- **HIPAA Security Risk Analysis** — annual formal risk analysis per 45 CFR § 164.308(a)(1)(ii)(A). Required.
- **Designated Privacy Officer + Security Officer** — both roles assigned and documented.
- **Workforce training** on HIPAA — annual.
- **Sanction policy** for workforce members violating HIPAA — required even though we hope never to invoke it.
- **Breach notification process** — documented, tested, with sub-60-day SLA.
- **Contingency plan** including data backup, disaster recovery, emergency mode operation.

All of this should be in place **before signing the first BAA**, not after. Customers' procurement teams will ask for the HIPAA risk analysis as part of due diligence.

## Cost

Realistic 18-month cost for a 5-10-person company:

| Line item | Cost |
|---|---|
| Vanta or Drata subscription | $20-40k/year |
| SOC 2 Type II audit (Year 1) | $40-75k |
| SOC 2 Type II renewal (Year 2) | $30-50k |
| HITRUST MyCSF subscription | $10-15k/year |
| HITRUST i1 assessor + cert | $75-100k |
| HITRUST r2 assessor + cert | $150-200k (extends into Year 2) |
| Fractional CISO (months 0-12) | $80-120k |
| Compliance manager (months 6+) | $100-140k |
| Pen tests (annual) | $20-40k |
| KnowBe4 / training | $5-10k |
| Background checks | $1-3k |

**Total Year 1**: roughly $300-500k. Year 2 drops to $200-300k as one-time setup costs roll off.

This is a real cost, and one of the strongest arguments for delaying SOC 2 until you have at least one paid customer or active deal pipeline that justifies the investment. Don't burn $400k chasing a certification before you've validated demand for the product.

## What customers will accept in the interim

Pre-SOC 2, an early-stage healthcare AI vendor can typically get past procurement with:

- **HIPAA BAA** signed with the customer.
- **Subprocessor list** with BAA status for each (Celias has this in `docs/subprocessors.md` — to be authored).
- **Security whitepaper** describing controls, architecture, encryption posture (`docs/security_whitepaper.md`).
- **Pen test report** (annual third-party penetration test).
- **Cyber and E&O insurance** at $5M+ aggregate.
- A clearly-stated SOC 2 timeline ("Type I by month 6, Type II by month 12") the customer can hold us to in the contract.

This is enough for design partner customers and early paid pilots. It is not enough for a Memorial Hermann or Mass General contract.
