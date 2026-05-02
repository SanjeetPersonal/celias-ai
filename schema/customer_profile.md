# Customer Profile Schema (v0.1)

A CustomerProfile describes a single Celias customer (a healthcare AI vendor) in enough detail that the Posture Engine can match them against the Living Regulatory Map and return their obligation set.

## Design rules

1. **Shared vocabulary with the regulation record.** Profile fields use the same enums (VendorType, DataType, CareSetting, Jurisdiction) as the regulation record. The shared vocabulary IS the matcher.
2. **Customer-truthful, not customer-aspirational.** Profiles describe what the customer's product *actually does today*, not what marketing says it does. The Posture Engine's value depends on this.
3. **Self-reported controls are claims, not proof.** The `current_controls` field is what the customer says they're doing. Gap analysis flags missing controls, but does not vouch for the controls that are present — that's what audit and outside counsel are for.
4. **Profile is versioned.** Postures change. We never overwrite, we mint a new `version` and link the prior. This is what makes the V2 audit log + Change Alerts possible.

## Fields

### Identity

| field | type | required | notes |
|---|---|---|---|
| `id` | string | yes | Stable ID, format `<short-name>-<seq>`, e.g. `acme-scribe-001` |
| `version` | string | yes | Semver. Bump minor for self-reported control updates, major for product/scope changes. |
| `supersedes` | string \| null | yes | Prior version ID, or null if first |
| `profile_status` | enum | yes | `active`, `superseded`, `draft` |
| `customer_name` | string | yes | Legal entity name |
| `customer_short_name` | string | yes | Brand/short name used in reports |

### Product

| field | type | required | notes |
|---|---|---|---|
| `product_name` | string | yes | The specific product this profile covers (a customer may have multiple) |
| `product_description` | string | yes | One-paragraph plain-English description |
| `vendor_types` | enum[] | yes | From VendorType — what category(ies) the product fits |
| `ai_behavior_summary` | string | yes | What the AI actually does (e.g., "transcribes clinical conversations and generates SOAP notes for clinician review and edit before signoff") |

### Data flows

| field | type | required | notes |
|---|---|---|---|
| `data_types_handled` | enum[] | yes | From DataType — every data type the product touches |
| `phi_handling_basis` | enum | yes | `business-associate-with-baa`, `direct-to-consumer-no-baa`, `de-identified-only`, `no-phi`, `mixed` |
| `subprocessors_with_phi` | object[] | yes | List of subprocessors (name, role, BAA status). Empty list explicitly means "none." |
| `phi_used_for_training` | boolean | yes | Whether PHI is used to train or fine-tune models |
| `phi_training_basis` | string \| null | no | If true: legal basis (BAA permission, authorization, de-id) |

### Geography & customer base

| field | type | required | notes |
|---|---|---|---|
| `operating_jurisdictions` | enum[] | yes | From Jurisdiction — every state where the product is sold or where patients/users are served |
| `target_customer_types` | enum[] | yes | `covered-entity-hospital`, `covered-entity-clinic`, `covered-entity-payer`, `covered-entity-physician-practice`, `direct-to-consumer`, `business-associate-as-customer`, `government` |
| `care_settings` | enum[] | yes | From CareSetting — where the product is used |

### Decision posture

| field | type | required | notes |
|---|---|---|---|
| `clinical_decision_role` | enum | yes | `final-decision-maker`, `recommendation-with-required-clinician-review`, `recommendation-with-optional-clinician-review`, `informational-only`, `no-clinical-content` |
| `patient_facing` | boolean | yes | Whether end users include patients (vs. only clinicians/staff) |
| `marketing_terms_used` | string[] | yes | Customer-facing product copy terms — used to flag prohibited terms (e.g., "therapist," "doctor") under WOPR/AB 406 |

### Self-reported controls

| field | type | required | notes |
|---|---|---|---|
| `current_controls` | Control[] | yes | List of controls the customer says they have in place. Each Control is structured: `claim` (the control statement), `verified` (whether Celias or counsel has confirmed it), `verification_evidence` (text describing what was verified — e.g., "BAA reviewed by counsel 2026-03-15"), `evidence_urls` (links to supporting documentation). |

Control object shape:

| field | type | required | notes |
|---|---|---|---|
| `claim` | string | yes | The control statement as the customer describes it |
| `verified` | boolean | yes | True if Celias or outside counsel has confirmed the control. False = customer self-attested only. |
| `verification_evidence` | string \| null | no | Description of what was verified and when |
| `evidence_urls` | HttpUrl[] | no | Links to supporting documentation |

The Posture Engine treats verified and claimed controls differently in the report. Verified controls produce `[VERIFIED]` evidence badges; claimed controls produce `[CLAIMED]` badges. Counsel-review-required obligations cannot be marked covered by claimed-only controls — they require verified evidence.

### Workflow hooks

| field | type | required | notes |
|---|---|---|---|
| `engagement_stage` | enum | yes | `discovery`, `design-partner`, `paid-pilot`, `paid-production`, `churned` |
| `last_assessed` | ISO date | yes | Date of last posture assessment |
| `next_assessment_due` | ISO date | yes | Default: last_assessed + 90 days |

### Metadata

| field | type | required | notes |
|---|---|---|---|
| `created_at` | ISO datetime | yes | When profile entered the system |
| `created_by` | string | yes | Who completed the profile (analyst name, "self-served," etc.) |
| `tags` | string[] | no | Free-form tags |
| `notes` | string | no | Analyst-only notes; not in customer-facing exports |

## Posture report shape

The matcher returns a PostureReport, not just a list of records. Each entry in the report has:

- The matched RegulationRecord
- A `match_reasons` list (which dimensions of the profile matched the record's scope)
- A `gap_analysis` object: `obligations_with_evidence` (where a `current_control` plausibly satisfies the obligation) vs. `obligations_without_evidence` (gaps)
- A `counsel_review_required` boolean propagated from the record
- A `severity` heuristic: `critical` (active enforcement, prohibition, or counsel-review-required), `high` (affirmative obligation in operating state), `medium` (federal baseline), `low` (informational)

The PostureReport itself includes:
- The CustomerProfile being assessed
- A summary count by severity
- A counsel-escalation list (every record with `requires_counsel_review: true`)
- A marketing-claims flag (any `marketing_terms_used` term that hits a prohibition like "therapist" in IL/NV)
- The standard Celias disclaimer
