# Hospital AI Governance Committee Pack — Schema (v0.1)

The "governance pack" is the bundle a customer sends to a hospital AI governance committee as part of vendor onboarding. It is V3 capability: targets the hospital-side procurement standard.

## Why this exists

Hospital AI governance committees ask vendors for the same dozen artifacts every time. Today this takes 40-80 hours per hospital because every vendor builds the pack from scratch. The Governance Pack generator assembles the pack in minutes from material Celias already has.

## Pack contents

| Section | Source | Format |
|---|---|---|
| Cover sheet + executive summary | CustomerProfile + posture summary | Markdown |
| Posture summary | Artifact Factory `posture_summary` | Markdown |
| Model card | Artifact Factory `model_card` | Markdown |
| Bias subgroup performance report | Artifact Factory `bias_subgroup_report` | Markdown |
| Vendor security questionnaire (autocompleted) | Questionnaire Autocomplete | Markdown table |
| Disclosure inventory | Disclosure Library, filtered by jurisdiction | Markdown table |
| Audit log capability statement | Audit Log schema doc | Markdown |
| Subprocessor / BAA list | Static reference (`docs/architecture.md` + vendor data) | Markdown table |
| V0 limitations + counsel-pending propagation | Standard | Markdown |

## Output format

V0 output is a single Markdown document with a table of contents. The first downstream V1 task is to render the same content as a multi-page PDF with bookmarks. PDF rendering is deferred; Markdown is the canonical source.

The pack also produces an optional zip bundle that includes:
- The Markdown pack
- A JSON export of the audit log chain (per `audit_log` schema)
- The signed disclosure inventory as a separate JSON

## Counsel-review propagation

The pack is `pending-outside-counsel`. The cover sheet carries the standard Celias disclaimer and a hospital-specific notice that the pack was generated automatically and the customer's compliance lead has read and approved it.

## Status discipline

- A pack carries a `pack_id` (UUID4) and `generated_at` timestamp at the top.
- Every embedded artifact carries its own pending-outside-counsel marker; the pack does not strip or override these.
- A regenerated pack does not edit the previous pack — it produces a new pack_id. Customers track which pack version they sent to which hospital.

## Schema (Python dataclass)

```python
@dataclass
class GovernancePack:
    pack_id: str
    customer_profile_id: str
    generated_at: str           # ISO datetime
    sections: list[PackSection] # Ordered list of named markdown sections
    embedded_artifacts: list[str]  # IDs of source artifacts
    counsel_review_status: str  # always "pending-outside-counsel"
    disclaimer: str
```

## Inputs

- A `CustomerProfile` (required)
- The current `PostureReport` for that profile (required)
- Customer-supplied `PerformanceData` (required for model card + bias report)
- A list of recent audit log events to summarize, OR an `AuditLog` to query

## Limits

- The pack does not invent performance numbers.
- The pack does not assert outside-counsel review of any embedded record or template.
- The pack does not overwrite or replace a hospital's own intake forms; it is a vendor-provided supplement.
