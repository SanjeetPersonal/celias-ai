# ChangeAlert + RecordDiff Schema (v0.1)

A ChangeAlert is a customer-facing notification that a regulation has changed in a way that affects them. The Change Alerts engine produces alerts from three trigger types, and ties each alert to a structured RecordDiff so customers can see exactly what changed.

## Trigger types

| Trigger | When |
|---|---|
| `version-update-major` | A regulation record's major version bumped (substantive change to obligations, scope, prohibitions, or penalties) |
| `version-update-minor` | A regulation record's minor version bumped (clarifications, new enforcement actions, citation refresh) |
| `effective-date-approaching` | A record's effective_date is within the alert window (default 90 days) and the customer operates in that jurisdiction |
| `stub-to-active` | A jurisdiction the customer operates in just gained an active record (Celias finished researching it) |
| `enforcement-action-added` | A new entry appeared in `enforcement_history` |

Trigger types overlap intentionally — a single change can fire multiple alerts. The CLI groups by record, not by trigger.

## RecordDiff

Compares two versions of the same regulation record (matched by ID lineage via `supersedes`) and emits a structured diff.

| field | type | notes |
|---|---|---|
| `record_id_new` | string | The new record's ID |
| `record_id_old` | string \| null | The superseded record's ID, or null for new records |
| `version_old` | string \| null | |
| `version_new` | string | |
| `is_major_bump` | bool | New version's major segment > old's |
| `is_minor_bump` | bool | New version's minor segment > old's |
| `field_changes` | FieldChange[] | Discrete additions / removals / modifications |

FieldChange shape:

| field | type | notes |
|---|---|---|
| `field_name` | string | E.g. `affirmative_obligations`, `enforcement_history`, `effective_date` |
| `change_type` | enum | `added`, `removed`, `modified`, `value-changed` |
| `old_value` | any | |
| `new_value` | any | |
| `is_substantive` | bool | True if the change affects customer obligations; false for cosmetic changes |

## ChangeAlert

A single alert tied to a record change and a set of affected customers.

| field | type | notes |
|---|---|---|
| `alert_id` | string | Stable, format `alert-<record_id>-<seq>` |
| `issued_at` | ISO datetime | When alert was generated |
| `record_id` | string | The regulation record this alert is about |
| `record_short_name` | string | E.g. "TRAIGA", "WOPR Act" |
| `record_jurisdiction` | string | E.g. "us-tx" |
| `trigger_type` | enum | One of the trigger types above |
| `severity` | enum | `critical`, `high`, `medium`, `informational` |
| `change_summary` | string | One-paragraph human-readable explanation |
| `field_changes` | FieldChange[] | The structured diff (subset relevant to the alert) |
| `affected_profile_ids` | string[] | Customer profiles whose posture is affected |
| `recommended_actions` | object | profile_id → list[string], per-customer action list |
| `deadline` | ISO date \| null | Action deadline (for effective-date-approaching alerts) |
| `counsel_review_required` | bool | Inherits from the underlying record |
| `counsel_review_status` | enum | Inherited from the underlying record |
| `disclaimer` | string | Standard Celias carveout |

## Severity rubric

| Severity | When |
|---|---|
| `critical` | Major version bump that adds prohibitions or affirmative obligations affecting the customer; effective date within 30 days; new enforcement action in customer's jurisdiction |
| `high` | Major version bump that affects the customer; effective date within 31-60 days; counsel-review-required record changes |
| `medium` | Minor version bump; effective date within 61-90 days; new coverage (stub→active) |
| `informational` | Clarifications, citation refresh, non-substantive |

## Recommended actions

Auto-generated based on the diff:

- New affirmative obligations → "Review and add controls covering: [obligations]"
- New prohibitions → "Audit current behavior against new prohibitions"
- New marketing-term prohibitions → "Audit marketing copy for: [terms]"
- Effective date approaching → "Verify compliance posture is in place by [date]"
- New enforcement action → "Re-check posture in this jurisdiction; risk has materially changed"
- Stub-to-active → "Run posture report; new obligations may apply"

## Engine entry point

```
detect_alerts(
    records_now: list[RegulationRecord],
    records_baseline: list[RegulationRecord],   # optional — for version-update detection
    profiles: list[CustomerProfile],
    today: date,
    upcoming_window_days: int = 90,
) -> list[ChangeAlert]
```

## Alert discipline

- An alert never fires for a record marked `pending-outside-counsel` without surfacing that status prominently.
- Alerts include their `disclaimer` field; CLI always renders it.
- An alert with `affected_profile_ids = []` is informational only and does not page anyone.
- Counsel-review propagation is non-negotiable: any alert whose underlying record requires counsel review carries that flag.
