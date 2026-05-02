# Questionnaire Question Schema (v0.1)

A QuestionnaireQuestion is a canonical version of a question that hospitals (or their procurement teams) ask AI vendors during the security and AI governance review. The Autocomplete engine takes a list of questions, a CustomerProfile, the regulatory map, the customer's posture, and the disclosure library, and produces draft answers.

## Design rules

1. **Canonical, not verbatim.** Hospitals phrase the same question 50 different ways. The schema captures one canonical form plus aliases. The autocompleter matches incoming wording to the canonical question.
2. **Answers are templated, not free-form.** Every question has an `answer_template` that draws from structured sources — customer profile fields, posture-engine outputs, disclosure library template IDs, regulatory record citations. This makes answers traceable and updates automatic when posture changes.
3. **Confidence is computed, not declared.** The autocompleter scores each draft answer high/medium/low based on whether the supporting controls are verified, whether the answer touches a counsel-review-required record, and whether the customer's posture exposes a gap.
4. **Counsel-review propagates.** Any question whose answer touches a counsel-review-required record inherits that flag. Customer must escalate before submitting that answer.

## Fields

### Identity

| field | type | required | notes |
|---|---|---|---|
| `id` | string | yes | Format `<topic>-<short>-<seq>`, e.g. `phi-baa-status-001` |
| `version` | string | yes | Semver |
| `supersedes` | string \| null | yes | Prior version ID, or null |
| `question_status` | enum | yes | `active`, `superseded`, `draft` |

### Question

| field | type | required | notes |
|---|---|---|---|
| `canonical_text` | string | yes | The Celias-canonical form of the question |
| `question_aliases` | string[] | yes | Alternate phrasings observed in real questionnaires (used for fuzzy matching) |
| `category` | enum | yes | `data-handling`, `model-governance`, `clinical-oversight`, `state-disclosure`, `bias-and-fairness`, `audit-and-logging`, `incident-response`, `vendor-management`, `marketing-claims`, `infrastructure-security` |

### Linkage

| field | type | required | notes |
|---|---|---|---|
| `related_records` | string[] | no | Regulation record IDs the question's answer cites |
| `related_posture_tags` | string[] | no | posture_engine_tags this question is keyed to |
| `related_template_ids` | string[] | no | Disclosure templates whose existence the answer references |

### Answer template

| field | type | required | notes |
|---|---|---|---|
| `answer_template` | string | yes | The answer text with substitution markers (see Substitution Grammar below) |
| `placeholders` | string[] | yes | Every placeholder used in answer_template, validated to match |

### Counsel review

| field | type | required | notes |
|---|---|---|---|
| `counsel_review_status` | enum | yes | `pending-outside-counsel` or `outside-counsel-reviewed` |
| `counsel_reviewer` | string | yes | Counsel name, or `celias-bot+counsel` for AI-drafted-pending |
| `counsel_review_date` | ISO date | yes | When last reviewed |
| `next_review_due` | ISO date | yes | Default review_date + 180 days |

### Metadata

| field | type | required | notes |
|---|---|---|---|
| `created_at` | ISO datetime | yes | When question entered the bank |
| `tags` | string[] | no | Free-form tags |
| `disclaimer_text` | string | yes | Standard Celias carveout |

## Substitution grammar

Answer templates support typed placeholders that the autocompleter resolves from structured sources:

| Marker | Resolves to |
|---|---|
| `{PROFILE.field_name}` | Customer profile field, e.g. `{PROFILE.customer_name}`, `{PROFILE.phi_handling_basis}` |
| `{POSTURE.has_match:record_id}` | Boolean: does the posture include this record? |
| `{POSTURE.evidence:record_id:obligation_keyword}` | The first verified control evidencing an obligation matching `obligation_keyword` on `record_id`, or "[GAP]" if none |
| `{POSTURE.controls_for_tag:tag_name}` | Comma-separated verified controls bearing the named posture_engine_tag |
| `{LIBRARY.template_title:template_id}` | The title of a disclosure template, used to reference it in answers |
| `{CITE:record_id}` | Formatted citation block for the record (statute name + § + URL) |
| `{INPUT:variable_name}` | Customer-provided runtime input (for things the engine can't infer) |

If a marker resolves to a gap or missing field, the autocompleter:
- Replaces it with `[GAP — please provide]` in the rendered answer
- Drops the answer's confidence score
- Lists the missing input in the report's `gaps` field

## Confidence scoring

| Level | Conditions |
|---|---|
| `high` | All `{POSTURE.evidence}` lookups resolve to verified controls; no counsel-review records; all `{INPUT}` markers provided |
| `medium` | At least one control was claimed-only, OR question references counsel-review-required record but evidence is verified, OR some `{INPUT}` markers were provided as defaults |
| `low` | Question touches a counsel-review-required record AND lacks verified evidence, OR multiple gaps, OR critical `{INPUT}` markers missing |
| `gap` | The question has no plausible answer for this customer — typically because the customer's posture doesn't exercise the question's domain |

## Status discipline

- `draft` questions never appear in autocomplete output.
- `active` is the default surface.
- `outside-counsel-reviewed` answers carry the badge in customer-facing output; everything else carries `[PENDING OUTSIDE COUNSEL]`.
