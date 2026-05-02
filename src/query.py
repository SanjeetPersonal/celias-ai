"""
Query engine over the Living Regulatory Map.

This is the read-side primitive that every downstream V1 module uses:
the Posture Engine, Disclosure Library, Questionnaire Autocomplete, and
Change Alerts all call into Query() with different filter sets.

Keep this module pure — no I/O beyond the loader.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

from .models import (
    CareSetting,
    DataType,
    Jurisdiction,
    RecordStatus,
    RegulationRecord,
    RequirementCategory,
    VendorType,
)


@dataclass
class QueryFilter:
    """A composable filter over the regulatory map."""
    jurisdictions: Optional[list[Jurisdiction]] = None
    vendor_types: Optional[list[VendorType]] = None
    data_types: Optional[list[DataType]] = None
    settings: Optional[list[CareSetting]] = None
    requirement_categories: Optional[list[RequirementCategory]] = None
    record_statuses: Optional[list[RecordStatus]] = field(
        default_factory=lambda: [RecordStatus.ACTIVE]
    )
    text_contains: Optional[str] = None
    tag_any: Optional[list[str]] = None
    posture_tag_any: Optional[list[str]] = None


def _match_record(rec: RegulationRecord, f: QueryFilter) -> bool:
    if f.record_statuses and rec.record_status not in [s.value for s in f.record_statuses]:
        return False
    if f.jurisdictions and rec.jurisdiction not in [j.value for j in f.jurisdictions]:
        return False
    if f.vendor_types:
        wanted = {v.value for v in f.vendor_types}
        if not (wanted & set(rec.applies_to_vendor_types)):
            # ANY_HEALTHCARE_AI is a wildcard — matches every vendor query.
            if VendorType.ANY_HEALTHCARE_AI.value not in rec.applies_to_vendor_types:
                return False
    if f.data_types:
        wanted = {d.value for d in f.data_types}
        if not (wanted & set(rec.applies_to_data_types)):
            return False
    if f.settings:
        wanted = {s.value for s in f.settings}
        if not (wanted & set(rec.applies_to_setting)):
            if CareSetting.ANY.value not in rec.applies_to_setting:
                return False
    if f.requirement_categories:
        if rec.requirement_category not in [c.value for c in f.requirement_categories]:
            return False
    if f.text_contains:
        needle = f.text_contains.lower()
        haystack = " ".join([
            rec.statute_short_name,
            rec.requirement_summary,
            rec.requirement_detail,
            rec.citation,
            " ".join(rec.affirmative_obligations),
            " ".join(rec.prohibitions),
        ]).lower()
        if needle not in haystack:
            return False
    if f.tag_any:
        if not (set(f.tag_any) & set(rec.tags)):
            return False
    if f.posture_tag_any:
        if not (set(f.posture_tag_any) & set(rec.posture_engine_tags)):
            return False
    return True


def query(records: Iterable[RegulationRecord], f: QueryFilter) -> list[RegulationRecord]:
    """Return records matching the filter, preserving load order."""
    return [r for r in records if _match_record(r, f)]


def by_id(records: Iterable[RegulationRecord], record_id: str) -> Optional[RegulationRecord]:
    for r in records:
        if r.id == record_id:
            return r
    return None
