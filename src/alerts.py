"""
Celias AI — Change Alerts + Impact Analysis (V1 Module 5).

When a regulation record changes — version bump, new enforcement action,
effective date approaching, stub→active — customers whose posture is
affected need to know what changed, who's impacted, and what to do by when.

Pure functions. No I/O.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Iterable, Optional

from .models import (
    CounselReviewStatus,
    Jurisdiction,
    RecordStatus,
    RegulationRecord,
)
from .profile import CustomerProfile


# --- Enums ----------------------------------------------------------------


class TriggerType(str, Enum):
    VERSION_UPDATE_MAJOR = "version-update-major"
    VERSION_UPDATE_MINOR = "version-update-minor"
    EFFECTIVE_DATE_APPROACHING = "effective-date-approaching"
    STUB_TO_ACTIVE = "stub-to-active"
    ENFORCEMENT_ACTION_ADDED = "enforcement-action-added"


class AlertSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    INFORMATIONAL = "informational"


class FieldChangeType(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"
    VALUE_CHANGED = "value-changed"


# --- Data shapes ----------------------------------------------------------


@dataclass
class FieldChange:
    field_name: str
    change_type: FieldChangeType
    old_value: Any
    new_value: Any
    is_substantive: bool


@dataclass
class RecordDiff:
    record_id_new: str
    record_id_old: Optional[str]
    version_new: str
    version_old: Optional[str]
    is_major_bump: bool
    is_minor_bump: bool
    field_changes: list[FieldChange]


@dataclass
class ChangeAlert:
    alert_id: str
    issued_at: datetime
    record_id: str
    record_short_name: str
    record_jurisdiction: str
    trigger_type: TriggerType
    severity: AlertSeverity
    change_summary: str
    field_changes: list[FieldChange]
    affected_profile_ids: list[str]
    recommended_actions: dict[str, list[str]]
    deadline: Optional[date]
    counsel_review_required: bool
    counsel_review_status: str
    disclaimer: str


STANDARD_ALERT_DISCLAIMER = (
    "This alert surfaces a regulatory change and is not legal advice. Customers "
    "must engage qualified counsel to confirm whether and how their compliance "
    "posture must adjust. Items requiring counsel review must be escalated "
    "before any production-facing action. Celias AI carries E&O coverage but "
    "the customer remains the legally responsible party."
)


# --- Diff engine ---------------------------------------------------------


_SUBSTANTIVE_FIELDS = {
    "effective_date", "applies_to_vendor_types", "applies_to_data_types",
    "applies_to_setting", "requirement_category", "affirmative_obligations",
    "prohibitions", "penalty_structure", "enforcement_authority",
    "enforcement_history", "prohibited_marketing_terms",
    "requires_counsel_review", "counsel_review_status",
}


def _parse_semver(v: str) -> tuple[int, int, int]:
    parts = v.split(".")
    return int(parts[0]), int(parts[1]), int(parts[2])


def _list_diff(field_name: str, old: list, new: list) -> list[FieldChange]:
    """Compare two lists; emit FieldChange entries for added / removed."""
    old_set = {repr(x) for x in old}
    new_set = {repr(x) for x in new}
    out: list[FieldChange] = []
    added = [x for x in new if repr(x) not in old_set]
    removed = [x for x in old if repr(x) not in new_set]
    if added:
        out.append(FieldChange(
            field_name=field_name,
            change_type=FieldChangeType.ADDED,
            old_value=None,
            new_value=added,
            is_substantive=field_name in _SUBSTANTIVE_FIELDS,
        ))
    if removed:
        out.append(FieldChange(
            field_name=field_name,
            change_type=FieldChangeType.REMOVED,
            old_value=removed,
            new_value=None,
            is_substantive=field_name in _SUBSTANTIVE_FIELDS,
        ))
    return out


def compute_diff(old: RegulationRecord, new: RegulationRecord) -> RecordDiff:
    """Compute a structured diff between two versions of a regulation record."""
    field_changes: list[FieldChange] = []

    # Scalar fields
    for fld in (
        "effective_date", "requirement_category", "requirement_summary",
        "requirement_detail", "penalty_structure",
        "requires_counsel_review", "counsel_review_status",
    ):
        old_v = getattr(old, fld)
        new_v = getattr(new, fld)
        if old_v != new_v:
            field_changes.append(FieldChange(
                field_name=fld,
                change_type=FieldChangeType.VALUE_CHANGED,
                old_value=old_v,
                new_value=new_v,
                is_substantive=fld in _SUBSTANTIVE_FIELDS,
            ))

    # List fields — emit added/removed FieldChange entries
    for fld in (
        "applies_to_vendor_types", "applies_to_data_types", "applies_to_setting",
        "affirmative_obligations", "prohibitions",
        "enforcement_authority", "enforcement_history",
        "prohibited_marketing_terms",
    ):
        old_v = getattr(old, fld)
        new_v = getattr(new, fld)
        field_changes.extend(_list_diff(fld, old_v, new_v))

    # Versioning
    old_major, old_minor, _ = _parse_semver(old.version)
    new_major, new_minor, _ = _parse_semver(new.version)
    is_major = new_major > old_major
    is_minor = (new_major == old_major) and (new_minor > old_minor)

    return RecordDiff(
        record_id_new=new.id,
        record_id_old=old.id,
        version_new=new.version,
        version_old=old.version,
        is_major_bump=is_major,
        is_minor_bump=is_minor,
        field_changes=field_changes,
    )


# --- Affected-profile detection ------------------------------------------


def _profile_affected_by_record(profile: CustomerProfile, record: RegulationRecord) -> bool:
    """Mirror the Posture Engine's match logic — does this record apply to this profile?"""
    # Jurisdiction
    if record.jurisdiction == Jurisdiction.US_FEDERAL.value:
        pass  # federal always applies
    elif record.jurisdiction not in profile.operating_jurisdictions:
        return False
    # Vendor type
    from .models import VendorType
    if VendorType.ANY_HEALTHCARE_AI.value not in record.applies_to_vendor_types:
        if not (set(record.applies_to_vendor_types) & set(profile.vendor_types)):
            return False
    # Data type
    if not (set(record.applies_to_data_types) & set(profile.data_types_handled)):
        return False
    # Setting
    from .models import CareSetting
    if CareSetting.ANY.value not in record.applies_to_setting:
        if not (set(record.applies_to_setting) & set(profile.care_settings)):
            return False
    return True


# --- Recommended actions -------------------------------------------------


def _recommended_actions(diff: Optional[RecordDiff], record: RegulationRecord, trigger: TriggerType, deadline: Optional[date]) -> list[str]:
    """Generate per-record recommended actions based on the trigger and diff."""
    actions: list[str] = []
    if trigger == TriggerType.STUB_TO_ACTIVE:
        actions.append(
            f"Run a fresh posture report — {record.statute_short_name} now applies to your operating profile."
        )
    if trigger == TriggerType.EFFECTIVE_DATE_APPROACHING and deadline:
        actions.append(
            f"Verify compliance posture is in place by {deadline} (effective date of {record.statute_short_name})."
        )
    if diff:
        for fc in diff.field_changes:
            if not fc.is_substantive:
                continue
            if fc.field_name == "affirmative_obligations" and fc.change_type == FieldChangeType.ADDED:
                obls = fc.new_value or []
                actions.append(
                    f"Review and add controls covering {len(obls)} new affirmative obligation(s): "
                    + "; ".join(obls[:2])
                    + (f" (+ {len(obls) - 2} more)" if len(obls) > 2 else "")
                )
            elif fc.field_name == "prohibitions" and fc.change_type == FieldChangeType.ADDED:
                pros = fc.new_value or []
                actions.append(
                    f"Audit current behavior against {len(pros)} new prohibition(s): "
                    + "; ".join(pros[:2])
                    + (f" (+ {len(pros) - 2} more)" if len(pros) > 2 else "")
                )
            elif fc.field_name == "prohibited_marketing_terms" and fc.change_type == FieldChangeType.ADDED:
                terms = fc.new_value or []
                actions.append(
                    f"Audit product copy and marketing for newly prohibited term(s): {', '.join(terms)}"
                )
            elif fc.field_name == "enforcement_history" and fc.change_type == FieldChangeType.ADDED:
                actions.append(
                    f"Risk has materially changed — re-check posture and consider counsel review of recent enforcement action(s)."
                )
            elif fc.field_name == "effective_date":
                actions.append(
                    f"Effective date moved from {fc.old_value} to {fc.new_value} — re-check timeline."
                )
            elif fc.field_name == "counsel_review_status":
                actions.append(
                    f"Counsel review status changed: {fc.old_value} → {fc.new_value}. Verify customer-facing materials match."
                )
    if not actions:
        actions.append("Re-run posture report to confirm impact; no specific action recommended.")
    return actions


# --- Severity ------------------------------------------------------------


def _severity_for_diff(diff: RecordDiff, record: RegulationRecord, today: date) -> AlertSeverity:
    """Severity heuristic per schema rubric."""
    has_substantive_addition = any(
        fc.is_substantive and fc.change_type in (FieldChangeType.ADDED, FieldChangeType.VALUE_CHANGED)
        for fc in diff.field_changes
    )
    new_enforcement = any(
        fc.field_name == "enforcement_history" and fc.change_type == FieldChangeType.ADDED
        for fc in diff.field_changes
    )

    if diff.is_major_bump and has_substantive_addition:
        return AlertSeverity.CRITICAL
    if new_enforcement:
        return AlertSeverity.CRITICAL
    if diff.is_major_bump:
        return AlertSeverity.HIGH
    if record.requires_counsel_review:
        return AlertSeverity.HIGH
    if diff.is_minor_bump:
        return AlertSeverity.MEDIUM
    return AlertSeverity.INFORMATIONAL


def _severity_for_deadline(days_to_deadline: int) -> AlertSeverity:
    if days_to_deadline <= 30:
        return AlertSeverity.CRITICAL
    if days_to_deadline <= 60:
        return AlertSeverity.HIGH
    return AlertSeverity.MEDIUM


# --- Alert builders ------------------------------------------------------


_TRIGGER_TO_SUMMARY = {
    TriggerType.VERSION_UPDATE_MAJOR: "Major substantive update to {name} ({juris}). New obligations or scope changes; review immediately.",
    TriggerType.VERSION_UPDATE_MINOR: "Clarification/refresh on {name} ({juris}); minor changes only.",
    TriggerType.EFFECTIVE_DATE_APPROACHING: "{name} ({juris}) becomes effective on {date}. Confirm posture by then.",
    TriggerType.STUB_TO_ACTIVE: "Celias has finished researching {juris}: {name} now applies to customers operating there.",
    TriggerType.ENFORCEMENT_ACTION_ADDED: "New enforcement action recorded under {name} ({juris}). Risk has materially changed.",
}


def _summary(trigger: TriggerType, record: RegulationRecord, deadline: Optional[date]) -> str:
    template = _TRIGGER_TO_SUMMARY[trigger]
    return template.format(
        name=record.statute_short_name,
        juris=record.jurisdiction,
        date=deadline.isoformat() if deadline else "(see record)",
    )


_ALERT_SEQ = 0


def _next_alert_id(record_id: str) -> str:
    global _ALERT_SEQ
    _ALERT_SEQ += 1
    return f"alert-{record_id}-{_ALERT_SEQ:04d}"


def _build_alert(
    record: RegulationRecord,
    trigger: TriggerType,
    severity: AlertSeverity,
    change_summary: str,
    field_changes: list[FieldChange],
    affected_profiles: list[CustomerProfile],
    diff: Optional[RecordDiff],
    deadline: Optional[date],
    issued_at: datetime,
) -> ChangeAlert:
    base_actions = _recommended_actions(diff, record, trigger, deadline)
    rec_actions: dict[str, list[str]] = {}
    for p in affected_profiles:
        rec_actions[p.id] = list(base_actions)
    return ChangeAlert(
        alert_id=_next_alert_id(record.id),
        issued_at=issued_at,
        record_id=record.id,
        record_short_name=record.statute_short_name,
        record_jurisdiction=record.jurisdiction,
        trigger_type=trigger,
        severity=severity,
        change_summary=change_summary,
        field_changes=field_changes,
        affected_profile_ids=[p.id for p in affected_profiles],
        recommended_actions=rec_actions,
        deadline=deadline,
        counsel_review_required=record.requires_counsel_review,
        counsel_review_status=record.counsel_review_status,
        disclaimer=STANDARD_ALERT_DISCLAIMER,
    )


# --- Main entry point ----------------------------------------------------


def detect_alerts(
    records_now: Iterable[RegulationRecord],
    records_pending: Iterable[RegulationRecord],
    profiles: Iterable[CustomerProfile],
    today: Optional[date] = None,
    upcoming_window_days: int = 90,
) -> list[ChangeAlert]:
    """
    Detect all alerts for the current state of the world.

    `records_now` is the active map. `records_pending` is staged updates
    (e.g. a v1.1.0 about to replace a v1.0.0). Comparing them produces
    version-update alerts. Effective-date and stub-to-active alerts are
    derived from `records_now` alone.
    """
    today = today or date.today()
    issued_at = datetime.now(tz=timezone.utc)
    profiles_list = list(profiles)
    records_list = list(records_now)
    pending_list = list(records_pending)

    records_by_id = {r.id: r for r in records_list}
    alerts: list[ChangeAlert] = []

    # 1. Version-update alerts (new pending vs. its predecessor).
    for new_rec in pending_list:
        if not new_rec.supersedes:
            continue
        old_rec = records_by_id.get(new_rec.supersedes)
        if old_rec is None:
            continue
        diff = compute_diff(old_rec, new_rec)
        if not diff.field_changes:
            continue
        affected = [p for p in profiles_list if _profile_affected_by_record(p, new_rec)]
        # Treat enforcement-action-added as its own trigger if that's the only change
        only_enforcement_added = (
            all(fc.field_name == "enforcement_history" and fc.change_type == FieldChangeType.ADDED
                for fc in diff.field_changes)
        )
        if only_enforcement_added:
            trigger = TriggerType.ENFORCEMENT_ACTION_ADDED
        elif diff.is_major_bump:
            trigger = TriggerType.VERSION_UPDATE_MAJOR
        else:
            trigger = TriggerType.VERSION_UPDATE_MINOR
        severity = _severity_for_diff(diff, new_rec, today)
        summary = _summary(trigger, new_rec, None)
        alerts.append(_build_alert(
            record=new_rec,
            trigger=trigger,
            severity=severity,
            change_summary=summary,
            field_changes=diff.field_changes,
            affected_profiles=affected,
            diff=diff,
            deadline=None,
            issued_at=issued_at,
        ))

    # 2. Effective-date-approaching alerts (records still in the future).
    for record in records_list:
        if record.record_status != RecordStatus.ACTIVE.value:
            continue
        if record.effective_date <= today:
            continue
        days_to = (record.effective_date - today).days
        if days_to > upcoming_window_days:
            continue
        affected = [p for p in profiles_list if _profile_affected_by_record(p, record)]
        if not affected:
            continue
        severity = _severity_for_deadline(days_to)
        summary = _summary(TriggerType.EFFECTIVE_DATE_APPROACHING, record, record.effective_date)
        alerts.append(_build_alert(
            record=record,
            trigger=TriggerType.EFFECTIVE_DATE_APPROACHING,
            severity=severity,
            change_summary=summary,
            field_changes=[],
            affected_profiles=affected,
            diff=None,
            deadline=record.effective_date,
            issued_at=issued_at,
        ))

    # 3. Stub-to-active is detected by comparing pending (active) records
    #    to current map records that are still stub. Treat any pending record
    #    whose ID matches an active map record's ID with status=stub as a
    #    stub-to-active transition.
    pending_by_id = {r.id: r for r in pending_list}
    for record_id, pending in pending_by_id.items():
        if pending.record_status != RecordStatus.ACTIVE.value:
            continue
        old = records_by_id.get(record_id)
        if old is not None and old.record_status == RecordStatus.STUB.value:
            affected = [p for p in profiles_list if _profile_affected_by_record(p, pending)]
            if not affected:
                continue
            summary = _summary(TriggerType.STUB_TO_ACTIVE, pending, None)
            alerts.append(_build_alert(
                record=pending,
                trigger=TriggerType.STUB_TO_ACTIVE,
                severity=AlertSeverity.MEDIUM,
                change_summary=summary,
                field_changes=[],
                affected_profiles=affected,
                diff=None,
                deadline=None,
                issued_at=issued_at,
            ))

    return alerts
