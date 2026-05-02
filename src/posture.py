"""
Celias AI — Posture Engine.

Takes a CustomerProfile and the Living Regulatory Map; returns a structured
PostureReport identifying applicable obligations, prohibitions, gaps against
self-reported controls, marketing-claims risk, counsel-escalation set,
upcoming-vs-in-force buckets, and coverage gaps.

Pure function — no I/O. The CLI and downstream modules call into this.

Design notes:
  - The matcher is a 4-dimensional AND across jurisdiction, vendor type,
    data type, and care setting. All four must match.
  - Gap analysis uses stemming + a healthcare-compliance synonym map to
    reduce false-positive gaps. It is still keyword-based and will under-
    claim semantic matches; the report's footer discloses this.
  - Severity is behavior-aware: prohibitions only count as CRITICAL when
    they actually fit the customer's behavior or when the record carries
    counsel-review-required or active enforcement history.
  - Verified vs claimed controls are tracked separately. A counsel-review-
    required obligation cannot be satisfied by a claimed-only control.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Iterable, Optional

from .disclosure import DisclosureTemplate, TemplateStatus
from .models import (
    CareSetting,
    Jurisdiction,
    RecordStatus,
    RegulationRecord,
    VendorType,
)
from .profile import Control, CustomerProfile


# --- Severity enum --------------------------------------------------------


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class EvidenceLevel(str, Enum):
    VERIFIED = "verified"
    CLAIMED = "claimed"
    NONE = "none"


# --- Result data types ----------------------------------------------------


@dataclass
class ControlEvidence:
    """A single piece of control evidence supporting an obligation."""
    control_claim: str
    verified: bool


@dataclass
class ObligationGap:
    """Per-obligation gap analysis with verification awareness."""
    obligation: str
    evidence_level: EvidenceLevel
    evidence: list[ControlEvidence] = field(default_factory=list)


@dataclass
class RecommendedDisclosure:
    """A disclosure template recommended for a matched record."""
    template_id: str
    template_title: str
    template_status: str
    available_variants: list[str]
    counsel_review_status: str  # 'pending-outside-counsel' or 'outside-counsel-reviewed'


@dataclass
class MatchedRecord:
    """A regulation record that applies to a customer profile."""
    record: RegulationRecord
    match_reasons: list[str]
    obligations_with_evidence: list[ObligationGap]
    obligations_without_evidence: list[ObligationGap]
    prohibitions: list[str]
    counsel_review_required: bool
    severity: Severity
    severity_rationale: str
    recommended_disclosures: list[RecommendedDisclosure] = field(default_factory=list)


@dataclass
class MarketingFlag:
    term_in_marketing: str       # the customer's marketing phrase that triggered
    matched_word: str            # the prohibited term that hit (e.g., "therapist")
    record_id: str
    statute_short_name: str
    jurisdiction: str
    prohibition_text: str


@dataclass
class CoverageGap:
    """A jurisdiction the customer operates in that Celias has not yet researched."""
    jurisdiction: str
    stub_count: int
    note: str


@dataclass
class PostureReport:
    profile: CustomerProfile
    in_force: list[MatchedRecord]      # effective_date <= today
    upcoming: list[MatchedRecord]      # effective_date > today
    marketing_flags: list[MarketingFlag]
    counsel_escalations: list[MatchedRecord]
    coverage_gaps: list[CoverageGap]
    summary_by_severity: dict[str, int]
    disclaimer: str
    v0_limitations: str


# --- Constants ------------------------------------------------------------


STANDARD_DISCLAIMER = (
    "This posture report surfaces regulatory obligations and is not legal "
    "advice. Customers must engage qualified counsel to review and approve "
    "any interpretation before relying on it. Items flagged for counsel "
    "review must be escalated before any customer-facing or production use. "
    "Celias AI carries E&O coverage but the customer remains the legally "
    "responsible party."
)

V0_LIMITATIONS_DISCLOSURE = (
    "V0 LIMITATIONS — IMPORTANT: "
    "Gap analysis is keyword-based with light stemming and synonym matching; "
    "it conservatively under-claims evidence (controls that semantically "
    "satisfy an obligation but don't share keywords may be flagged as gaps). "
    "Customer-reported controls marked [CLAIMED] have not been independently "
    "verified by Celias or counsel — only [VERIFIED] controls are vouched for. "
    "Counsel-review-required obligations are never marked covered by claimed-only "
    "controls. Coverage gaps list jurisdictions where Celias's regulatory research "
    "is incomplete; absence of an applicable record in those jurisdictions is not "
    "evidence of compliance. Marketing-claim flags use word-boundary matching "
    "against analyst-curated prohibited-term lists per record."
)


# --- Tokenization & stemming ---------------------------------------------


_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = frozenset({
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with",
    "is", "are", "be", "at", "by", "from", "as", "that", "this", "any",
    "must", "shall", "may", "not", "no", "all", "before", "after", "each",
    "ai", "celias", "use", "used", "using", "have", "had", "has", "do",
    "does", "did", "such", "where", "when", "if", "their", "they", "we",
    "our", "your", "us", "you", "his", "her", "its", "every", "before",
    "during", "via", "etc", "e", "g", "i", "ie",
})

# Healthcare-compliance synonym map — bidirectional. Lowercase keys.
# Adding a pair here makes both terms equivalent for gap-analysis matching.
# Keep this list narrow and curated — over-broad synonyms create false positives.
_SYNONYMS = {
    "baa": {"baa", "baas", "business-associate", "business-associate-agreement"},
    "phi": {"phi", "protected-health-information"},
    "subprocessor": {"subprocessor", "subcontractor", "sub-processor", "sub-contractor"},
    "subcontractor": {"subprocessor", "subcontractor", "sub-processor", "sub-contractor"},
    "subprocessors": {"subprocessor", "subcontractor", "sub-processor", "sub-contractor"},
    "subcontractors": {"subprocessor", "subcontractor", "sub-processor", "sub-contractor"},
    "covered": {"covered", "covered-entity", "covered-entities"},
    "physician": {"physician", "doctor", "clinician"},
    "clinician": {"physician", "doctor", "clinician"},
    "hipaa": {"hipaa", "health-insurance-portability-accountability"},
    "audit": {"audit", "logging", "logs"},
    "logs": {"audit", "logging", "logs"},
    "risk-analysis": {"risk-analysis", "risk-assessment"},
    "consent": {"consent", "authorization"},
    "review": {"review", "signoff", "sign-off", "verification", "attestation"},
    "signoff": {"review", "signoff", "sign-off", "verification", "attestation"},
}


def _tokens(s: str) -> set[str]:
    return set(_TOKEN_RE.findall(s.lower()))


def _stem(tok: str) -> str:
    """
    Light suffix-stripping stemmer — handles plurals and -ing forms.
    Conservative: never produces a token shorter than 3 chars.
    """
    if len(tok) > 4:
        if tok.endswith("ies"):
            return tok[:-3] + "y"
        if tok.endswith("es") and len(tok) > 4:
            return tok[:-2]
        if tok.endswith("s") and not tok.endswith("ss"):
            return tok[:-1]
        if tok.endswith("ing") and len(tok) > 5:
            return tok[:-3]
        if tok.endswith("ed") and len(tok) > 4:
            return tok[:-2]
    return tok


def _expand_with_synonyms(tokens: set[str]) -> set[str]:
    """Add synonyms for any token that has them. Stemmed tokens are also expanded."""
    out = set(tokens)
    for tok in tokens:
        if tok in _SYNONYMS:
            out.update(_SYNONYMS[tok])
    return out


def _normalize_tokens(s: str) -> set[str]:
    """Tokenize → drop stopwords → stem → expand with synonyms."""
    raw = _tokens(s)
    stemmed = {_stem(t) for t in raw if t not in _STOPWORDS}
    return _expand_with_synonyms(stemmed)


# --- Matching primitives --------------------------------------------------


def _jurisdiction_matches(record: RegulationRecord, profile: CustomerProfile) -> tuple[bool, str]:
    if record.jurisdiction == Jurisdiction.US_FEDERAL.value:
        return True, "federal baseline (always applies)"
    if record.jurisdiction in profile.operating_jurisdictions:
        return True, f"customer operates in {record.jurisdiction}"
    return False, ""


def _vendor_matches(record: RegulationRecord, profile: CustomerProfile) -> tuple[bool, str]:
    if VendorType.ANY_HEALTHCARE_AI.value in record.applies_to_vendor_types:
        return True, "applies to any healthcare AI"
    overlap = set(record.applies_to_vendor_types) & set(profile.vendor_types)
    if overlap:
        return True, f"vendor type match: {sorted(overlap)}"
    return False, ""


def _data_matches(record: RegulationRecord, profile: CustomerProfile) -> tuple[bool, str]:
    overlap = set(record.applies_to_data_types) & set(profile.data_types_handled)
    if overlap:
        return True, f"data type match: {sorted(overlap)}"
    return False, ""


def _setting_matches(record: RegulationRecord, profile: CustomerProfile) -> tuple[bool, str]:
    if CareSetting.ANY.value in record.applies_to_setting:
        return True, "applies to any care setting"
    overlap = set(record.applies_to_setting) & set(profile.care_settings)
    if overlap:
        return True, f"care setting match: {sorted(overlap)}"
    return False, ""


def _record_applies(record: RegulationRecord, profile: CustomerProfile) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    for matcher in (_jurisdiction_matches, _vendor_matches, _data_matches, _setting_matches):
        ok, reason = matcher(record, profile)
        if not ok:
            return False, []
        reasons.append(reason)
    return True, reasons


# --- Gap analysis ---------------------------------------------------------


_MIN_OVERLAP = 2  # Minimum normalized-token overlap to count as evidence


def _evidence_for_obligation(
    obligation: str,
    controls: list[Control],
    counsel_review_required: bool,
) -> tuple[EvidenceLevel, list[ControlEvidence]]:
    """
    Return (evidence_level, supporting_controls).

    Counsel-review-required obligations: only [VERIFIED] controls count.
    Non-counsel-review obligations: [VERIFIED] preferred; falls back to [CLAIMED].
    """
    obligation_norm = _normalize_tokens(obligation)
    if not obligation_norm:
        return EvidenceLevel.NONE, []

    verified_hits: list[ControlEvidence] = []
    claimed_hits: list[ControlEvidence] = []

    for ctrl in controls:
        ctrl_norm = _normalize_tokens(ctrl.claim)
        if len(obligation_norm & ctrl_norm) >= _MIN_OVERLAP:
            ev = ControlEvidence(control_claim=ctrl.claim, verified=ctrl.verified)
            (verified_hits if ctrl.verified else claimed_hits).append(ev)

    if counsel_review_required:
        # Only verified evidence counts for counsel-review obligations.
        if verified_hits:
            return EvidenceLevel.VERIFIED, verified_hits
        return EvidenceLevel.NONE, []

    if verified_hits:
        return EvidenceLevel.VERIFIED, verified_hits + claimed_hits
    if claimed_hits:
        return EvidenceLevel.CLAIMED, claimed_hits
    return EvidenceLevel.NONE, []


def _gap_analysis(
    record: RegulationRecord, profile: CustomerProfile
) -> tuple[list[ObligationGap], list[ObligationGap]]:
    with_evidence: list[ObligationGap] = []
    without_evidence: list[ObligationGap] = []
    for obligation in record.affirmative_obligations:
        level, evidence = _evidence_for_obligation(
            obligation, profile.current_controls, record.requires_counsel_review
        )
        gap = ObligationGap(obligation=obligation, evidence_level=level, evidence=evidence)
        if level == EvidenceLevel.NONE:
            without_evidence.append(gap)
        else:
            with_evidence.append(gap)
    return with_evidence, without_evidence


# --- Marketing claims (word-boundary, per-record analyst-curated terms) --


def _word_boundary_search(needle: str, haystack: str) -> bool:
    """Word-boundary regex match — 'therapy' will NOT match inside 'psychotherapy'."""
    pattern = r"\b" + re.escape(needle.lower()) + r"\b"
    return re.search(pattern, haystack.lower()) is not None


def _check_marketing_claims(
    profile: CustomerProfile, records: Iterable[RegulationRecord]
) -> list[MarketingFlag]:
    """
    For each marketing phrase the customer uses, check whether any of its
    word-boundary tokens hits a prohibited term curated on a record that
    applies to one of the customer's operating jurisdictions.
    """
    flags: list[MarketingFlag] = []
    op_juris = set(profile.operating_jurisdictions)

    for record in records:
        if not record.prohibited_marketing_terms:
            continue
        if record.jurisdiction not in op_juris and record.jurisdiction != Jurisdiction.US_FEDERAL.value:
            continue
        for phrase in profile.marketing_terms_used:
            for prohibited in record.prohibited_marketing_terms:
                if _word_boundary_search(prohibited, phrase):
                    # Tie the flag to the most relevant prohibition text on the record
                    # (first prohibition that mentions this term, or the first prohibition
                    # if none mention it directly).
                    relevant = next(
                        (p for p in record.prohibitions if _word_boundary_search(prohibited, p)),
                        record.prohibitions[0] if record.prohibitions else "(see record)"
                    )
                    flags.append(MarketingFlag(
                        term_in_marketing=phrase,
                        matched_word=prohibited,
                        record_id=record.id,
                        statute_short_name=record.statute_short_name,
                        jurisdiction=record.jurisdiction,
                        prohibition_text=relevant,
                    ))
                    break  # One flag per (phrase, record) is enough.
    return flags


# --- Severity (behavior-aware, enforcement-aware) ------------------------


def _severity(
    record: RegulationRecord,
    obligations_without_evidence: list[ObligationGap],
    marketing_flags_for_record: list[MarketingFlag],
) -> tuple[Severity, str]:
    """
    Severity is customer-specific, not record-property-only.

    CRITICAL when ANY of:
      - Marketing-flag actually fires for this record (the prohibition fits the customer's behavior)
      - Record has a non-empty enforcement_history (active enforcement risk)
      - Counsel-review-required AND there's at least one un-evidenced obligation
    HIGH when:
      - State-level record with un-evidenced affirmative obligations
      - OR counsel-review-required (even without un-evidenced obligations)
    MEDIUM when:
      - Federal baseline with un-evidenced affirmative obligations
      - OR state-level record fully covered by evidence
    LOW when:
      - Fully-covered federal baseline, or informational-only
    """
    rationale_parts: list[str] = []

    if marketing_flags_for_record:
        rationale_parts.append(
            f"marketing-flag fires (terms: {[f.term_in_marketing for f in marketing_flags_for_record]})"
        )
        return Severity.CRITICAL, "; ".join(rationale_parts)

    if record.enforcement_history:
        rationale_parts.append(f"active enforcement history ({len(record.enforcement_history)} action(s))")
        return Severity.CRITICAL, "; ".join(rationale_parts)

    if record.requires_counsel_review and obligations_without_evidence:
        rationale_parts.append(
            f"counsel-review-required and {len(obligations_without_evidence)} obligation(s) without verified evidence"
        )
        return Severity.CRITICAL, "; ".join(rationale_parts)

    if record.requires_counsel_review:
        return Severity.HIGH, "counsel-review-required (no un-evidenced obligations, but interpretation must be approved)"

    is_federal = record.jurisdiction == Jurisdiction.US_FEDERAL.value
    if obligations_without_evidence:
        if is_federal:
            return Severity.MEDIUM, f"federal baseline with {len(obligations_without_evidence)} un-evidenced obligation(s)"
        return Severity.HIGH, f"state-level with {len(obligations_without_evidence)} un-evidenced obligation(s)"

    if is_federal:
        return Severity.LOW, "federal baseline, all obligations evidenced"
    return Severity.MEDIUM, "state-level, all obligations evidenced"


# --- Coverage gaps --------------------------------------------------------


def _coverage_gaps(
    profile: CustomerProfile, all_records: Iterable[RegulationRecord]
) -> list[CoverageGap]:
    """
    For every jurisdiction the customer operates in, check whether Celias has
    any active records there. If only stubs (or nothing), report a coverage gap.
    """
    records_by_juris_active: dict[str, int] = {}
    records_by_juris_stub: dict[str, int] = {}
    for r in all_records:
        if r.record_status == RecordStatus.ACTIVE.value:
            records_by_juris_active[r.jurisdiction] = records_by_juris_active.get(r.jurisdiction, 0) + 1
        elif r.record_status == RecordStatus.STUB.value:
            records_by_juris_stub[r.jurisdiction] = records_by_juris_stub.get(r.jurisdiction, 0) + 1

    gaps: list[CoverageGap] = []
    for juris in profile.operating_jurisdictions:
        active_count = records_by_juris_active.get(juris, 0)
        stub_count = records_by_juris_stub.get(juris, 0)
        if active_count == 0:
            note = (
                f"No active records yet for {juris} ({stub_count} stub(s) in research backlog). "
                f"Absence of applicable records is NOT evidence of zero obligations."
            )
            gaps.append(CoverageGap(jurisdiction=juris, stub_count=stub_count, note=note))
    return gaps


# --- Public entry point --------------------------------------------------


def assess_posture(
    profile: CustomerProfile,
    records: Iterable[RegulationRecord],
    today: Optional[date] = None,
    disclosure_templates: Optional[Iterable[DisclosureTemplate]] = None,
) -> PostureReport:
    """
    Match a customer profile against the regulatory map.

    Records with `record_status != active` are excluded from matching but are
    used for coverage-gap reporting.

    If disclosure_templates is provided, each matched record gets
    `recommended_disclosures` populated by joining record.disclosure_template_ids
    against the active templates that fit the customer's vendor types.
    """
    today = today or date.today()
    all_records = list(records)
    active_records = [r for r in all_records if r.record_status == RecordStatus.ACTIVE.value]

    # Build a lookup of active disclosure templates by ID, filtered to ones
    # that apply to at least one of the customer's vendor types.
    templates_by_id: dict[str, DisclosureTemplate] = {}
    if disclosure_templates is not None:
        customer_vendors = set(profile.vendor_types)
        for t in disclosure_templates:
            if t.template_status != TemplateStatus.ACTIVE.value:
                continue
            template_vendors = set(t.applicable_to_vendor_types)
            # ANY_HEALTHCARE_AI on the template side is a wildcard.
            applies = (
                VendorType.ANY_HEALTHCARE_AI.value in template_vendors
                or bool(customer_vendors & template_vendors)
            )
            if applies:
                templates_by_id[t.id] = t

    # First pass: marketing flags (needed by severity calc).
    marketing_flags = _check_marketing_claims(profile, active_records)
    flags_by_record: dict[str, list[MarketingFlag]] = {}
    for f in marketing_flags:
        flags_by_record.setdefault(f.record_id, []).append(f)

    # Second pass: match each record and compute severity.
    matched_in_force: list[MatchedRecord] = []
    matched_upcoming: list[MatchedRecord] = []
    for record in active_records:
        applies, reasons = _record_applies(record, profile)
        if not applies:
            continue
        with_ev, without_ev = _gap_analysis(record, profile)
        severity, rationale = _severity(
            record, without_ev, flags_by_record.get(record.id, [])
        )
        # Join disclosure templates if available.
        recommended: list[RecommendedDisclosure] = []
        for tid in record.disclosure_template_ids:
            t = templates_by_id.get(tid)
            if t is not None:
                recommended.append(RecommendedDisclosure(
                    template_id=t.id,
                    template_title=t.title,
                    template_status=t.template_status,
                    available_variants=[v.name for v in t.variants],
                    counsel_review_status=t.counsel_review_status,
                ))

        m = MatchedRecord(
            record=record,
            match_reasons=reasons,
            obligations_with_evidence=with_ev,
            obligations_without_evidence=without_ev,
            prohibitions=list(record.prohibitions),
            counsel_review_required=record.requires_counsel_review,
            severity=severity,
            severity_rationale=rationale,
            recommended_disclosures=recommended,
        )
        if record.effective_date <= today:
            matched_in_force.append(m)
        else:
            matched_upcoming.append(m)

    severity_order = {
        Severity.CRITICAL.value: 0,
        Severity.HIGH.value: 1,
        Severity.MEDIUM.value: 2,
        Severity.LOW.value: 3,
    }
    sort_key = lambda m: (severity_order[m.severity.value], m.record.jurisdiction, m.record.id)
    matched_in_force.sort(key=sort_key)
    matched_upcoming.sort(key=sort_key)

    summary = {s.value: 0 for s in Severity}
    for m in matched_in_force:
        summary[m.severity.value] += 1

    counsel_escalations = [m for m in matched_in_force + matched_upcoming if m.counsel_review_required]
    coverage_gaps = _coverage_gaps(profile, all_records)

    return PostureReport(
        profile=profile,
        in_force=matched_in_force,
        upcoming=matched_upcoming,
        marketing_flags=marketing_flags,
        counsel_escalations=counsel_escalations,
        coverage_gaps=coverage_gaps,
        summary_by_severity=summary,
        disclaimer=STANDARD_DISCLAIMER,
        v0_limitations=V0_LIMITATIONS_DISCLOSURE,
    )
