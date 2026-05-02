# Tamper-Evident Audit Log Schema (v0.1)

The Audit Log is V2 infrastructure. It captures every model interaction — input, output, clinician edit, override, signoff — in an append-only, hash-chained log that customers can produce on demand for regulators, hospital governance committees, or their own incident response.

## Why this exists

Three regulatory drivers force this:

1. **HIPAA Security Rule** (45 CFR § 164.312) requires "audit controls" sufficient to record and examine activity in systems containing ePHI.
2. **State AI laws** — TX TRAIGA, NV AB 406, UT AIPA — implicitly or explicitly require records of clinician verification, AI-decision documentation, and disclosure events.
3. **Hospital procurement** — every AI governance committee asks for a tamper-evident audit log as part of due diligence.

The architecture choice — hash-chained append-only entries — makes after-the-fact tampering computationally infeasible. The provider cannot retroactively edit an entry without breaking the chain, which a verifier can detect in O(n) time.

## Entry shape

Every log entry is a JSON object. Fields:

| field | type | required | notes |
|---|---|---|---|
| `entry_id` | string | yes | UUID4 |
| `sequence_number` | int | yes | Monotonically increasing, gap-free, per-customer |
| `timestamp` | ISO datetime | yes | UTC, microsecond precision |
| `customer_profile_id` | string | yes | Which customer this entry belongs to |
| `event_type` | enum | yes | `model_input`, `model_output`, `clinician_edit`, `clinician_signoff`, `override`, `disclosure_shown`, `consent_captured`, `incident`, `breach_event` |
| `subject_ref` | string \| null | no | Hashed reference to the patient/user (never PHI in clear; salted hash) |
| `payload_hash` | string | yes | SHA-256 of the entry's payload field, hex-encoded |
| `payload` | object | yes | The actual event content (model input, output, edit, etc.) |
| `previous_entry_hash` | string \| null | yes | SHA-256 of the prior entry's full canonical form, or null for genesis |
| `entry_hash` | string | yes | SHA-256 of (sequence_number + timestamp + customer_profile_id + event_type + payload_hash + previous_entry_hash), hex-encoded |
| `actor_id` | string | yes | Who performed the action (clinician ID, system, customer ID) |
| `actor_role` | enum | yes | `clinician`, `patient`, `customer-system`, `celias-system`, `admin` |
| `signing_key_id` | string | yes | Identifier of the key used to sign this entry; supports key rotation |

## Hash chain

Each entry's `entry_hash` includes the `previous_entry_hash`. To tamper with entry N requires recomputing entries N, N+1, ..., end-of-chain. With per-customer chains and write-ahead persistence, this is computationally infeasible after the chain has been distributed (e.g., to a customer's compliance officer, to a notary service, or to a customer-side audit endpoint).

The genesis entry (sequence_number=0) has `previous_entry_hash=null` and is fixed at customer onboarding.

## Verification

`verify_chain(entries) → ChainVerification` walks the chain from genesis, recomputes each entry's hash, and confirms every link. Returns either:
- `valid: true` with `entries_verified: int`
- `valid: false` with `first_invalid_sequence: int`, `reason: str`

## Privacy

PHI never appears in the audit log in clear. Entries reference subjects via salted SHA-256 hashes. The `payload` field can contain summarized model inputs/outputs, but full PHI payloads should be stored encrypted in a customer-managed PHI store with the audit log carrying only references.

## Export

`export_chain(customer_id, start_sequence, end_sequence) → ChainExport` produces a signed bundle suitable for delivery to regulators or hospital auditors. The bundle includes the full chain, the verification proof, and the Celias product carveout.

## Status discipline

Audit log entries are immutable by design. There is no edit, delete, or reorder operation. Corrections happen by appending a new entry with `event_type: "incident"` referencing the incorrect prior entry's `entry_id`.
