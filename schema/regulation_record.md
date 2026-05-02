# Regulation Record Schema (v0.1)

The atomic unit of the Living Regulatory Map. One JSON file per record. Every downstream V1 module — Posture Engine, Questionnaire Autocomplete, Disclosure Library, Change Alerts — queries this schema.

## Design rules

1. **Every record cites primary source.** No second-hand summaries. If we can't cite the statute, regulator guidance, or enforcement action, the record doesn't ship.
2. **Schema is a one-way door.** Once downstream modules query a field, removing or renaming it breaks them. Add fields freely; deprecate carefully.
3. **No inferred legal conclusions in record fields.** Records describe what the law *says*. Interpretation lives in `interpretation_notes` and is gated by `requires_counsel_review`.
4. **Records are versioned.** When a statute changes, we don't overwrite — we mint a new `version` and link to the prior. This is what makes Change Alerts possible.

## Fields

### Identity

| field | type | required | notes |
|---|---|---|---|
| `id` | string | yes | Stable ID, format `<jurisdiction>-<short-name>-<seq>`, e.g. `tx-traiga-001` |
| `version` | string | yes | Semver-style, e.g. `1.0.0`. Bump minor for clarification, major for substantive change. |
| `supersedes` | string \| null | yes | ID of prior version, or null if first |
| `record_status` | enum | yes | `active`, `superseded`, `stub`, `draft` |

### Jurisdiction and citation

| field | type | required | notes |
|---|---|---|---|
| `jurisdiction` | enum | yes | `us-federal`, `us-ca`, `us-ny`, `us-tx`, `us-il`, `us-nv`, `us-ut`, `us-fl`, `us-ma`, `us-wa`, `us-nj` |
| `statute_short_name` | string | yes | Common name, e.g. "TRAIGA", "WOPR Act" |
| `citation` | string | yes | Formal citation, e.g. "Tex. Bus. & Com. Code §§ 552.001 et seq." |
| `effective_date` | ISO date | yes | When the obligation binds |
| `enacted_date` | ISO date | no | When signed into law (may differ from effective date) |
| `source_urls` | string[] | yes | Primary source URLs (statute text, regulator guidance) |

### Scope (who it applies to)

| field | type | required | notes |
|---|---|---|---|
| `applies_to_vendor_types` | enum[] | yes | `ambient-scribe`, `ai-prior-auth`, `mental-health-ai`, `clinical-decision-support`, `imaging-ai`, `chatbot-patient-facing`, `revenue-cycle-ai`, `any-healthcare-ai` |
| `applies_to_data_types` | enum[] | yes | `phi`, `clinical-audio`, `de-identified`, `non-phi-clinical`, `consumer-health` |
| `applies_to_setting` | enum[] | yes | `inpatient`, `outpatient`, `telehealth`, `direct-to-consumer`, `payer-side`, `any` |
| `scope_exclusions` | string \| null | no | Free-text on what's *not* in scope |

### Requirement

| field | type | required | notes |
|---|---|---|---|
| `requirement_category` | enum | yes | `disclosure`, `consent`, `clinician-attestation`, `audit-log`, `bias-monitoring`, `data-handling`, `model-card`, `incident-reporting`, `licensure`, `prohibition` |
| `requirement_summary` | string | yes | One-sentence plain-English summary |
| `requirement_detail` | string | yes | Multi-paragraph description of what the regulated entity must do |
| `affirmative_obligations` | string[] | yes | Discrete actions required (used by Posture Engine to generate task lists) |
| `prohibitions` | string[] | yes | Discrete things forbidden |

### Penalties and enforcement

| field | type | required | notes |
|---|---|---|---|
| `penalty_structure` | string | yes | E.g. "Up to $X per violation per day; private right of action for actual damages" |
| `enforcement_authority` | string[] | yes | E.g. ["Texas Attorney General", "Texas HHSC"] |
| `enforcement_history` | object[] | no | Known enforcement actions, settlements, guidance letters |
| `prohibited_marketing_terms` | string[] | yes | Specific marketing terms this record prohibits when used to a regulated audience. E.g. IL WOPR includes ["therapist", "counselor", "therapy"]. Empty list means the record does not directly prohibit marketing terms. Used by the Posture Engine's marketing-claims check via word-boundary match. |

### Workflow hooks

| field | type | required | notes |
|---|---|---|---|
| `disclosure_template_ids` | string[] | no | IDs into the Disclosure Library — populated when Library exists |
| `questionnaire_question_ids` | string[] | no | IDs into the Questionnaire bank — populated when Autocomplete exists |
| `posture_engine_tags` | string[] | yes | Tags the Posture Engine uses to match this record to a customer profile |

### Interpretation and counsel

| field | type | required | notes |
|---|---|---|---|
| `interpretation_notes` | string | no | Celias's read on ambiguous language. Conservative reading per playbook. |
| `requires_counsel_review` | boolean | yes | True if interpretation is novel or contested. Gate before customer-facing use. |
| `disclaimer_text` | string | yes | Carveout text shown anywhere this record surfaces externally. Standard wording per celias-legal/legal-safeguards. |
| `open_questions` | string[] | no | Things we don't yet know — feeds the regulatory analyst backlog |

### Metadata

| field | type | required | notes |
|---|---|---|---|
| `created_at` | ISO datetime | yes | When record entered the Map |
| `last_reviewed` | ISO date | yes | Last time a Celias regulatory analyst confirmed accuracy |
| `next_review_due` | ISO date | yes | Default: last_reviewed + 90 days |
| `reviewer` | string | yes | Who reviewed (analyst name or "celias-bot+counsel") |
| `tags` | string[] | no | Free-form tags for slicing |

## Stub records

A `stub` record is an acknowledgement that an obligation likely exists in this jurisdiction but Celias hasn't yet researched it to publishable standard. Stubs require: `id`, `jurisdiction`, `statute_short_name` (best guess), `record_status: stub`, `open_questions` (what we need to find out). They never surface in customer-facing outputs — they're internal backlog only.

## Versioning rules

- Minor (1.0.0 → 1.1.0): clarification, citation update, new enforcement action added
- Major (1.0.0 → 2.0.0): substantive change to obligations, scope, or penalties
- The Change Alert module fires on major version bumps and on stub → active transitions
