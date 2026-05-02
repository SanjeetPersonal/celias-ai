# Disclosure Template Schema (v0.1)

A DisclosureTemplate is a counsel-reviewed, jurisdiction-specific piece of consent or notice copy that customers can paste into product UI. The Library is the answer to "what exact text do I show patients in California to comply with AB 3030?"

## Design rules

1. **Counsel-reviewed before activation.** Templates ship as `draft` until a counsel reviewer signs off. Only `active` templates render in customer-facing output.
2. **One template, many variants.** A single obligation typically needs short and long forms (SMS vs portal), proactive vs on-request, English-first with extensible language. Variants share the obligation but vary by medium and length.
3. **Placeholders are explicit.** Every customer-fillable field is a named placeholder (`{PROVIDER_NAME}`, `{CONTACT_PHONE}`). The renderer rejects unfilled placeholders rather than silently emitting a `{PROVIDER_NAME}` literal.
4. **Templates are joined to regulation records, not duplicated.** A template references the records it satisfies via `satisfies_records: list[str]`. The Posture Engine uses the reverse join (`disclosure_template_ids` on RegulationRecord) to surface the right templates per applicable obligation.
5. **Templates are versioned.** Counsel re-reviews on a cadence; any change to text bumps the version. Old versions stay queryable for audit.

## Fields

### Identity

| field | type | required | notes |
|---|---|---|---|
| `id` | string | yes | Stable ID, format `<jurisdiction>-<short-name>-<seq>`, e.g. `ca-ab3030-clinical-disclaimer-001` |
| `version` | string | yes | Semver |
| `supersedes` | string \| null | yes | Prior version ID, or null if first |
| `template_status` | enum | yes | `active`, `superseded`, `draft` |
| `title` | string | yes | Short human-readable title |

### Linkage

| field | type | required | notes |
|---|---|---|---|
| `satisfies_records` | string[] | yes | RegulationRecord IDs this template helps satisfy. At least one. |
| `jurisdictions` | enum[] | yes | Mirror of the records' jurisdictions for filtering convenience |
| `applicable_to_vendor_types` | enum[] | yes | Vendor types this template fits |

### Content

| field | type | required | notes |
|---|---|---|---|
| `delivery_medium` | enum[] | yes | `web`, `email`, `sms`, `voice`, `print`, `patient-portal`, `clinician-ui`, `app-onboarding`, `recording-prelude` |
| `language` | string | yes | BCP-47 code, default `en` |
| `variants` | Variant[] | yes | Min 1. Each variant is a separate length/medium-targeted version. |

Variant object shape:

| field | type | required | notes |
|---|---|---|---|
| `name` | string | yes | E.g. `standard`, `short-sms`, `voice-prelude`, `long-form-portal` |
| `text` | string | yes | The actual copy with `{PLACEHOLDER}` markers |
| `placeholders` | string[] | yes | Every placeholder name used in `text`. Validated to match. |
| `character_count_max` | int \| null | no | If set, renderer warns when filled output exceeds the cap |

### Usage

| field | type | required | notes |
|---|---|---|---|
| `usage_notes` | string | yes | When to use this template — context, triggering workflow, audience |
| `when_not_to_use` | string | yes | Explicit anti-pattern guidance — when this template is wrong |

### Counsel review

| field | type | required | notes |
|---|---|---|---|
| `counsel_reviewer` | string | yes | Name of reviewing counsel, or `celias-bot+counsel` for AI-drafted-counsel-confirmed |
| `counsel_review_date` | ISO date | yes | When counsel last reviewed |
| `next_review_due` | ISO date | yes | Cadence — default counsel_review_date + 180 days |

### Metadata

| field | type | required | notes |
|---|---|---|---|
| `created_at` | ISO datetime | yes | When template entered the Library |
| `tags` | string[] | no | Free-form tags |
| `disclaimer_text` | string | yes | Standard Celias carveout — surfaces wherever the rendered output is shown to customers |

## Rendering rules

Render takes (template, variant_name, values_dict) → string.

- Every placeholder named in `variants[*].placeholders` must be present in `values_dict`. Missing → error, not silent default.
- Extra keys in `values_dict` → warning, not error (forward-compatibility).
- If `character_count_max` is set and the rendered output exceeds it → warning surfaced to caller.
- Placeholder substitution is literal `{KEY}` → value. No nested templating, no escaping.

## Status discipline

- `draft` templates never render in the Posture Engine output, never appear in customer-facing CLI views.
- `active` templates are the only ones returned by `for-profile` queries.
- `superseded` templates remain queryable by ID for audit but never surface in default views.
