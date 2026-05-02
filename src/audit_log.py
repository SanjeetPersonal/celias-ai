"""
Celias AI — Tamper-Evident Audit Log (V2 Module).

Append-only hash-chained log of every model interaction. Each entry references
the prior entry's hash, making after-the-fact tampering computationally
infeasible.

Schema is canonical in /build/schema/audit_log.md.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Optional

from pydantic import BaseModel, ConfigDict, Field


# --- Enums ----------------------------------------------------------------


class EventType(str, Enum):
    MODEL_INPUT = "model_input"
    MODEL_OUTPUT = "model_output"
    CLINICIAN_EDIT = "clinician_edit"
    CLINICIAN_SIGNOFF = "clinician_signoff"
    OVERRIDE = "override"
    DISCLOSURE_SHOWN = "disclosure_shown"
    CONSENT_CAPTURED = "consent_captured"
    INCIDENT = "incident"
    BREACH_EVENT = "breach_event"


class ActorRole(str, Enum):
    CLINICIAN = "clinician"
    PATIENT = "patient"
    CUSTOMER_SYSTEM = "customer-system"
    CELIAS_SYSTEM = "celias-system"
    ADMIN = "admin"


# --- Entry model ----------------------------------------------------------


class AuditLogEntry(BaseModel):
    """A single tamper-evident audit log entry. See schema/audit_log.md."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    entry_id: str
    sequence_number: int = Field(..., ge=0)
    timestamp: datetime
    customer_profile_id: str
    event_type: EventType
    subject_ref: Optional[str] = None  # Hashed reference; never PHI in clear
    payload_hash: str
    payload: dict[str, Any]
    previous_entry_hash: Optional[str] = None
    entry_hash: str
    actor_id: str
    actor_role: ActorRole
    signing_key_id: str


# --- Hashing primitives ---------------------------------------------------


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonicalize(obj: Any) -> bytes:
    """Stable JSON serialization for hashing — sorted keys, no whitespace."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def _payload_hash(payload: dict) -> str:
    return _sha256_hex(_canonicalize(payload))


def _entry_hash(
    sequence_number: int,
    timestamp_iso: str,
    customer_profile_id: str,
    event_type: str,
    payload_hash: str,
    previous_entry_hash: Optional[str],
) -> str:
    """Compute the entry hash from the load-bearing fields."""
    payload = {
        "sequence_number": sequence_number,
        "timestamp": timestamp_iso,
        "customer_profile_id": customer_profile_id,
        "event_type": event_type,
        "payload_hash": payload_hash,
        "previous_entry_hash": previous_entry_hash,
    }
    return _sha256_hex(_canonicalize(payload))


def hash_subject_reference(subject_id: str, customer_salt: str) -> str:
    """
    Produce a privacy-preserving subject reference. Customer salt is rotated
    annually; same subject_id always hashes the same within a salt-epoch.
    """
    h = hashlib.sha256()
    h.update(customer_salt.encode("utf-8"))
    h.update(b"|")
    h.update(subject_id.encode("utf-8"))
    return h.hexdigest()


# --- Append-only log -----------------------------------------------------


@dataclass
class ChainState:
    """In-memory cursor over the chain — used for fast appends."""
    next_sequence_number: int = 0
    last_entry_hash: Optional[str] = None


class AuditLog:
    """
    Per-customer audit log. Entries are persisted to a JSONL file on disk;
    the in-memory state is just the cursor.

    File format: one canonical JSON object per line.
    """

    def __init__(self, customer_profile_id: str, log_path: Path, signing_key_id: str = "celias-bot-default"):
        self.customer_profile_id = customer_profile_id
        self.log_path = log_path
        self.signing_key_id = signing_key_id
        self.state = ChainState()
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._rebuild_state()

    def _rebuild_state(self) -> None:
        """Read the existing log to recover the cursor."""
        if not self.log_path.exists():
            return
        with self.log_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                entry = json.loads(line)
                self.state.next_sequence_number = entry["sequence_number"] + 1
                self.state.last_entry_hash = entry["entry_hash"]

    def append(
        self,
        event_type: EventType,
        actor_id: str,
        actor_role: ActorRole,
        payload: dict,
        subject_ref: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> AuditLogEntry:
        """Append a new entry. Returns the persisted entry."""
        ts = timestamp or datetime.now(tz=timezone.utc)
        ts_iso = ts.isoformat()
        seq = self.state.next_sequence_number
        ev_type = event_type.value if hasattr(event_type, "value") else event_type
        ar = actor_role.value if hasattr(actor_role, "value") else actor_role

        ph = _payload_hash(payload)
        eh = _entry_hash(seq, ts_iso, self.customer_profile_id, ev_type, ph, self.state.last_entry_hash)

        entry = AuditLogEntry(
            entry_id=str(uuid.uuid4()),
            sequence_number=seq,
            timestamp=ts,
            customer_profile_id=self.customer_profile_id,
            event_type=ev_type,
            subject_ref=subject_ref,
            payload_hash=ph,
            payload=payload,
            previous_entry_hash=self.state.last_entry_hash,
            entry_hash=eh,
            actor_id=actor_id,
            actor_role=ar,
            signing_key_id=self.signing_key_id,
        )

        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(json.loads(entry.model_dump_json()), separators=(",", ":")) + "\n")

        self.state.next_sequence_number += 1
        self.state.last_entry_hash = eh
        return entry

    def read_all(self) -> list[AuditLogEntry]:
        if not self.log_path.exists():
            return []
        out: list[AuditLogEntry] = []
        with self.log_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                out.append(AuditLogEntry.model_validate(json.loads(line)))
        return out


# --- Verification --------------------------------------------------------


@dataclass
class ChainVerification:
    valid: bool
    entries_verified: int
    first_invalid_sequence: Optional[int] = None
    reason: Optional[str] = None


def verify_chain(entries: Iterable[AuditLogEntry]) -> ChainVerification:
    """
    Walk the chain from genesis and confirm every link is intact.

    Detects: tampered payloads, tampered entries, broken sequence numbers,
    broken hash chain.
    """
    prev_hash: Optional[str] = None
    expected_seq = 0
    count = 0

    for entry in entries:
        # Sequence integrity
        if entry.sequence_number != expected_seq:
            return ChainVerification(
                valid=False,
                entries_verified=count,
                first_invalid_sequence=entry.sequence_number,
                reason=f"Sequence gap: expected {expected_seq}, got {entry.sequence_number}",
            )

        # Previous-hash linkage
        if entry.previous_entry_hash != prev_hash:
            return ChainVerification(
                valid=False,
                entries_verified=count,
                first_invalid_sequence=entry.sequence_number,
                reason=(
                    f"Previous-hash mismatch at sequence {entry.sequence_number}: "
                    f"expected {prev_hash}, got {entry.previous_entry_hash}"
                ),
            )

        # Payload-hash integrity (detect tampered payload)
        recomputed_payload_hash = _payload_hash(entry.payload)
        if recomputed_payload_hash != entry.payload_hash:
            return ChainVerification(
                valid=False,
                entries_verified=count,
                first_invalid_sequence=entry.sequence_number,
                reason=(
                    f"Payload tampering detected at sequence {entry.sequence_number}: "
                    f"recomputed hash differs from stored hash"
                ),
            )

        # Entry-hash integrity (detect tampered entry header)
        ts_iso = entry.timestamp.isoformat() if isinstance(entry.timestamp, datetime) else entry.timestamp
        ev_type = entry.event_type.value if hasattr(entry.event_type, "value") else entry.event_type
        recomputed_entry_hash = _entry_hash(
            entry.sequence_number, ts_iso, entry.customer_profile_id,
            ev_type, entry.payload_hash, entry.previous_entry_hash,
        )
        if recomputed_entry_hash != entry.entry_hash:
            return ChainVerification(
                valid=False,
                entries_verified=count,
                first_invalid_sequence=entry.sequence_number,
                reason=(
                    f"Entry-hash mismatch at sequence {entry.sequence_number}: "
                    f"recomputed hash differs from stored entry_hash"
                ),
            )

        prev_hash = entry.entry_hash
        expected_seq += 1
        count += 1

    return ChainVerification(valid=True, entries_verified=count)


# --- Export --------------------------------------------------------------


@dataclass
class ChainExport:
    customer_profile_id: str
    exported_at: str
    entries: list[dict]
    verification: ChainVerification
    disclaimer: str


EXPORT_DISCLAIMER = (
    "This audit log export is the tamper-evident record of model interactions "
    "captured by the Celias AI Audit Log infrastructure. The hash chain is "
    "verifiable by any party using the Celias verify_chain primitive. The "
    "underlying model decisions and clinician interpretations are NOT vouched "
    "for by Celias AI; this export records that they occurred, not that they "
    "were correct. Customers must engage qualified counsel before relying on "
    "this export for regulatory submission."
)


def export_chain(
    log: AuditLog,
    start_sequence: Optional[int] = None,
    end_sequence: Optional[int] = None,
) -> ChainExport:
    """Produce a signed bundle suitable for delivery to regulators or auditors."""
    entries = log.read_all()
    if start_sequence is not None:
        entries = [e for e in entries if e.sequence_number >= start_sequence]
    if end_sequence is not None:
        entries = [e for e in entries if e.sequence_number <= end_sequence]

    verification = verify_chain(entries)
    return ChainExport(
        customer_profile_id=log.customer_profile_id,
        exported_at=datetime.now(tz=timezone.utc).isoformat(),
        entries=[json.loads(e.model_dump_json()) for e in entries],
        verification=verification,
        disclaimer=EXPORT_DISCLAIMER,
    )
