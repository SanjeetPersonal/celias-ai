# Hospital Evaluator + Vendor Evaluation Schemas (V3, v0.1)

V3 flips the buyer. V1 sold to vendors; V3 sells to hospital AI governance committees who use Celias to evaluate every AI vendor in their procurement pipeline. This schema defines the evaluator (the committee) and the evaluation (one assessment of one vendor).

When a hospital governance committee adopts Celias as its evaluation surface, every AI vendor that wants to sell to that hospital must produce a Celias posture report. That's the flywheel: hospitals demand Celias, vendors comply with Celias, the regulatory map becomes the de facto standard.

## HospitalEvaluator

The committee or hospital system performing AI vendor evaluations.

### Identity

| field | type | required | notes |
|---|---|---|---|
| `id` | string | yes | `<short-name>-<seq>`, e.g. `mid-atlantic-001` |
| `version` | string | yes | Semver |
| `evaluator_status` | enum | yes | `active`, `superseded`, `draft` |
| `committee_name` | string | yes | E.g. "Mid-Atlantic Health AI Governance Committee" |
| `hospital_system` | string | yes | The legal entity |
| `committee_chair` | string | yes | Name of the committee chair |

### Evaluation policy

| field | type | required | notes |
|---|---|---|---|
| `category_weights` | object | yes | Weights by Posture-Engine category (data-handling, clinical-oversight, model-governance, state-disclosure, etc.). Sum should be 1.0. |
| `decision_thresholds` | object | yes | `approve_max_critical: 0`, `approve_max_high: 2`, `conditional_max_critical: 1`, etc. Tunable per committee. |
| `required_artifacts` | string[] | yes | E.g. ["model-card", "bias-subgroup-report", "soc2-type-ii", "hitrust-i1"] |
| `prohibited_marketing_terms_extra` | string[] | no | Hospital-specific marketing-term restrictions in addition to those from the regulatory map |
| `custom_questions_ids` | string[] | no | Additional questionnaire questions the committee asks beyond the canonical set |
| `chai_alignment_required` | bool | yes | Whether CHAI assurance criteria are mandatory or informational |

### Operating context

| field | type | required | notes |
|---|---|---|---|
| `operating_jurisdictions` | enum[] | yes | The states the hospital operates in — drives which regulation records get applied to vendors |
| `care_settings_served` | enum[] | yes | Inpatient, outpatient, telehealth, etc. |
| `patient_populations` | string[] | yes | Free-text — pediatric, geriatric, mental health, etc. — guides which vendor types are even reviewable |

### Counsel + metadata

| field | type | required | notes |
|---|---|---|---|
| `counsel_review_status` | enum | yes | Standard pending-outside-counsel / outside-counsel-reviewed |
| `counsel_reviewer` | string | yes | Counsel name or `celias-bot+counsel` |
| `created_at` | ISO datetime | yes | |
| `tags` | string[] | no | |
| `disclaimer_text` | string | yes | Standard Celias carveout |

## VendorEvaluation

The assessment of one vendor by one committee. Combines the vendor's CustomerProfile + posture report with the evaluator's policy.

### Identity

| field | type | required | notes |
|---|---|---|---|
| `id` | string | yes | `<evaluator>-<vendor>-<seq>`, e.g. `mid-atlantic-acme-001` |
| `version` | string | yes | Semver |
| `evaluator_id` | string | yes | FK to HospitalEvaluator |
| `vendor_profile_id` | string | yes | FK to CustomerProfile |
| `evaluation_status` | enum | yes | `under-review`, `approved`, `conditional`, `declined`, `withdrawn` |

### Inputs (frozen at evaluation time)

| field | type | required | notes |
|---|---|---|---|
| `posture_report_snapshot` | object | yes | The full PostureReport at the time of evaluation — frozen so re-evaluation is auditable |
| `submitted_artifacts` | object[] | yes | Per required_artifact: artifact_type, url_or_id, submitted_at, accepted_at, accepted_by |
| `custom_question_answers` | object[] | yes | Hospital-specific question answers from the vendor |

### Outputs (computed)

| field | type | required | notes |
|---|---|---|---|
| `weighted_risk_score` | float | yes | Aggregate risk per category × weight |
| `category_breakdown` | object | yes | Per category: critical/high/medium/low counts, gap count |
| `chai_coverage` | object | no | If chai_alignment_required: per-criterion coverage |
| `decision_recommendation` | enum | yes | What the engine recommends; the committee makes the final call |
| `decision_rationale` | string | yes | One-paragraph explanation of why the recommendation lands where it does |
| `conditions` | string[] | no | If `conditional`: what the vendor must remediate |
| `escalations` | string[] | yes | Items requiring outside counsel review |

### Audit

| field | type | required | notes |
|---|---|---|---|
| `evaluator_notes` | string | no | Free-form committee notes |
| `voted_at` | ISO date | no | When the committee voted on the final decision |
| `voting_record` | string | no | "Approved 5-1, conditional on items A and B" |
| `expires_at` | ISO date | yes | Evaluations expire and require re-review (default: 12 months) |
| `disclaimer_text` | string | yes | Standard carveout |

## Decision recommendation logic

The engine produces a recommendation, not a decision. The committee makes the decision. Recommendation rules:

- **declined** if any: critical-severity prohibition that the vendor's behavior triggers (e.g. marketing-flag fires); marketing-claim fired AND the committee's hospital operates in that jurisdiction; counsel-review-required record with no verified evidence in the vendor's posture.
- **conditional** if any: required artifacts are missing; high-severity gaps without verified controls; CHAI coverage incomplete on mandatory criteria.
- **approved** if none of the above AND weighted risk score ≤ committee threshold.

Decision rationale is auto-generated and includes the specific records and reasons driving the recommendation.

## CHAI alignment mapping

When `chai_alignment_required` is true, the engine maps the vendor's posture and submitted artifacts against the CHAI assurance criteria:

- **Useful + Safe** — clinical decision role + clinician oversight controls
- **Equitable** — bias subgroup report submitted + subgroup performance documented
- **Reliable** — performance metrics in model card + drift monitoring controls
- **Effective** — validation methodology in model card + outcome data if submitted
- **Transparent** — model card + source attributes (HTI-1) submitted
- **Accountable** — audit log evidence + named responsible parties
- **Privacy-preserving** — HIPAA BAA + subprocessor BAAs + minimum-necessary controls

Each criterion gets a coverage status: `covered`, `partial`, `not-covered`, `not-applicable`. The output is a CHAI-coverage matrix the committee can paste into their evaluation memo.

## Status discipline

- Vendor evaluations are immutable once `voted_at` is set. Changes require a new evaluation with `supersedes` pointing to the prior one.
- A vendor's profile updating after evaluation does NOT auto-update the evaluation. The committee must re-evaluate.
- Evaluations expire on `expires_at`. The Change Alerts engine fires on expiration.
