"""
Celias AI — QuestionnaireQuestion model + Autocomplete engine.

A QuestionnaireQuestion is the canonical form of a question that hospitals
ask AI vendors during procurement / AI governance review. The Autocomplete
engine matches a CustomerProfile + the regulatory map + posture + the library
to draft answers with citations and confidence scoring.

Schema: /build/schema/questionnaire_question.md
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any, Iterable, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .disclosure import DisclosureTemplate
from .models import CounselReviewStatus, RegulationRecord


# --- Enums ----------------------------------------------------------------


class QuestionStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    DRAFT = "draft"


class QuestionCategory(str, Enum):
    DATA_HANDLING = "data-handling"
    MODEL_GOVERNANCE = "model-governance"
    CLINICAL_OVERSIGHT = "clinical-oversight"
    STATE_DISCLOSURE = "state-disclosure"
    BIAS_AND_FAIRNESS = "bias-and-fairness"
    AUDIT_AND_LOGGING = "audit-and-logging"
    INCIDENT_RESPONSE = "incident-response"
    VENDOR_MANAGEMENT = "vendor-management"
    MARKETING_CLAIMS = "marketing-claims"
    INFRASTRUCTURE_SECURITY = "infrastructure-security"


class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    GAP = "gap"


# --- Substitution markers (parser-side) -----------------------------------


_MARKER_RE = re.compile(r"\{([A-Z]+(?:\.[a-zA-Z_][a-zA-Z0-9_]*)?(?::[a-zA-Z0-9_\- ]+?)*)\}")


# --- Question model -------------------------------------------------------


class QuestionnaireQuestion(BaseModel):
    """A single canonical questionnaire question. See schema/questionnaire_question.md."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    # Identity
    id: str = Field(..., pattern=r"^[a-z]+(-[a-z0-9]+)+$")
    version: str = Field(..., pattern=r"^\d+\.\d+\.\d+$")
    supersedes: Optional[str] = None
    question_status: QuestionStatus

    # Question
    canonical_text: str = Field(..., min_length=5)
    question_aliases: list[str] = Field(default_factory=list)
    category: QuestionCategory

    # Linkage
    related_records: list[str] = Field(default_factory=list)
    related_posture_tags: list[str] = Field(default_factory=list)
    related_template_ids: list[str] = Field(default_factory=list)

    # Answer
    answer_template: str = Field(..., min_length=1)
    placeholders: list[str] = Field(default_factory=list)

    # Counsel
    counsel_review_status: CounselReviewStatus = CounselReviewStatus.PENDING_OUTSIDE_COUNSEL
    counsel_reviewer: str
    counsel_review_date: date
    next_review_due: date

    # Metadata
    created_at: datetime
    tags: list[str] = Field(default_factory=list)
    disclaimer_text: str

    # --- Validators ---

    @model_validator(mode="after")
    def _placeholders_match_template(self):
        in_text = set(_MARKER_RE.findall(self.answer_template))
        declared = set(self.placeholders)
        if in_text != declared:
            missing = in_text - declared
            extra = declared - in_text
            problems = []
            if missing:
                problems.append(f"in template but undeclared: {sorted(missing)}")
            if extra:
                problems.append(f"declared but not in template: {sorted(extra)}")
            raise ValueError(f"Question '{self.id}' placeholders mismatch: {'; '.join(problems)}")
        return self

    @field_validator("counsel_review_status")
    @classmethod
    def _enforce_counsel_authority(cls, v, info):
        if v == CounselReviewStatus.OUTSIDE_COUNSEL_REVIEWED.value or v == CounselReviewStatus.OUTSIDE_COUNSEL_REVIEWED:
            reviewer = info.data.get("counsel_reviewer", "")
            if reviewer and reviewer.lower().startswith("celias-bot"):
                raise ValueError(
                    f"Question claims outside-counsel-reviewed but reviewer is '{reviewer}'."
                )
        return v


# --- Result types ---------------------------------------------------------


@dataclass
class QuestionAnswer:
    """A drafted answer for one question."""
    question_id: str
    canonical_text: str
    category: str
    answer_text: str
    confidence: Confidence
    citations: list[str]                 # record IDs cited in the answer
    gaps: list[str]                      # markers that couldn't be resolved
    counsel_review_required: bool
    counsel_review_status: str           # propagated from question + records


@dataclass
class AutocompleteReport:
    """The full autocomplete output for a customer + question set."""
    profile_id: str
    customer_short_name: str
    answers: list[QuestionAnswer]
    summary_by_confidence: dict[str, int]
    counsel_escalations: list[QuestionAnswer]
    disclaimer: str


# --- Substitution engine --------------------------------------------------


def _resolve_marker(
    marker: str,
    profile: Any,
    posture_index: dict[str, Any],
    templates_by_id: dict[str, DisclosureTemplate],
    records_by_id: dict[str, RegulationRecord],
    inputs: dict[str, str],
    citations_collected: list[str],
    gaps_collected: list[str],
) -> str:
    """
    Resolve a single substitution marker.

    Markers (parsed without the surrounding braces):
      PROFILE.field
      POSTURE.has_match:record_id
      POSTURE.evidence:record_id:keyword
      POSTURE.controls_for_tag:tag
      LIBRARY.template_title:template_id
      CITE:record_id
      INPUT:name
    """
    parts = marker.split(":")
    head = parts[0]

    if head.startswith("PROFILE."):
        field_name = head.split(".", 1)[1]
        val = getattr(profile, field_name, None)
        if val is None:
            gaps_collected.append(marker)
            return f"[GAP — profile.{field_name} missing]"
        if isinstance(val, list):
            return ", ".join(str(x) for x in val) if val else "[none]"
        return str(val)

    if head == "POSTURE.has_match":
        if len(parts) < 2:
            return "[GAP — malformed marker]"
        record_id = parts[1]
        return "Yes" if record_id in posture_index else "No"

    if head == "POSTURE.evidence":
        if len(parts) < 3:
            return "[GAP — malformed marker]"
        record_id, keyword = parts[1], parts[2].lower()
        m = posture_index.get(record_id)
        if m is None:
            gaps_collected.append(marker)
            return "[GAP — record not applicable to this profile]"
        for og in m.obligations_with_evidence:
            if keyword in og.obligation.lower():
                # Prefer verified evidence; fall back to claimed.
                verified = [e for e in og.evidence if e.verified]
                if verified:
                    citations_collected.append(record_id)
                    return verified[0].control_claim
                if og.evidence:
                    citations_collected.append(record_id)
                    return f"[CLAIMED] {og.evidence[0].control_claim}"
        gaps_collected.append(marker)
        return f"[GAP — no evidence for '{keyword}' on {record_id}]"

    if head == "POSTURE.controls_for_tag":
        if len(parts) < 2:
            return "[GAP — malformed marker]"
        tag = parts[1]
        # Find verified controls in the customer profile that mention the tag's keywords.
        # (V0 heuristic: look for the tag's words in any current_controls.claim.)
        tag_words = {w.lower() for w in tag.split("-")}
        matches: list[str] = []
        for c in profile.current_controls:
            claim_words = {w.lower() for w in re.findall(r"[a-z]+", c.claim)}
            if tag_words & claim_words and c.verified:
                matches.append(c.claim)
        if not matches:
            gaps_collected.append(marker)
            return f"[GAP — no verified controls tagged '{tag}']"
        return "; ".join(matches)

    if head == "LIBRARY.template_title":
        if len(parts) < 2:
            return "[GAP — malformed marker]"
        template_id = parts[1]
        t = templates_by_id.get(template_id)
        if t is None:
            gaps_collected.append(marker)
            return f"[GAP — template {template_id} not loaded or not applicable]"
        return f'"{t.title}"'

    if head == "CITE":
        if len(parts) < 2:
            return "[GAP — malformed marker]"
        record_id = parts[1]
        r = records_by_id.get(record_id)
        if r is None:
            gaps_collected.append(marker)
            return f"[GAP — citation record {record_id} not loaded]"
        citations_collected.append(record_id)
        urls = ", ".join(str(u) for u in r.source_urls[:1])
        return f"{r.statute_short_name} ({r.citation}; {urls})"

    if head == "INPUT":
        if len(parts) < 2:
            return "[GAP — malformed marker]"
        name = parts[1]
        if name not in inputs:
            gaps_collected.append(marker)
            return f"[INPUT REQUIRED — {name}]"
        return str(inputs[name])

    return f"[UNKNOWN MARKER {marker}]"


def _render_answer(
    question: QuestionnaireQuestion,
    profile: Any,
    posture_index: dict[str, Any],
    templates_by_id: dict[str, DisclosureTemplate],
    records_by_id: dict[str, RegulationRecord],
    inputs: dict[str, str],
) -> tuple[str, list[str], list[str]]:
    """
    Render the answer template. Returns (answer_text, citations, gaps).
    """
    citations: list[str] = []
    gaps: list[str] = []

    def repl(m: re.Match) -> str:
        marker = m.group(1)
        return _resolve_marker(
            marker, profile, posture_index, templates_by_id, records_by_id, inputs,
            citations, gaps,
        )

    rendered = _MARKER_RE.sub(repl, question.answer_template)
    return rendered, sorted(set(citations)), sorted(set(gaps))


# --- Confidence scoring ---------------------------------------------------


def _score_confidence(
    question: QuestionnaireQuestion,
    answer_text: str,
    citations: list[str],
    gaps: list[str],
    records_by_id: dict[str, RegulationRecord],
    posture_index: dict[str, Any],
) -> Confidence:
    """Compute confidence based on gaps, claimed-vs-verified evidence, and counsel-review."""
    if not citations and not gaps:
        # No citations and no gaps means a static answer. Treat as medium unless verified.
        return Confidence.MEDIUM
    if gaps and len(gaps) >= 2:
        return Confidence.GAP
    if gaps:
        return Confidence.LOW

    # Check for [CLAIMED] markers in answer text — indicates claimed-only evidence
    has_claimed = "[CLAIMED]" in answer_text
    # Check if any cited record is counsel-review-required AND has un-evidenced obligations
    counsel_with_gaps = any(
        records_by_id.get(rid)
        and records_by_id[rid].requires_counsel_review
        and posture_index.get(rid)
        and posture_index[rid].obligations_without_evidence
        for rid in citations
    )

    if counsel_with_gaps:
        return Confidence.LOW
    if has_claimed:
        return Confidence.MEDIUM
    return Confidence.HIGH


# --- Public entry point ---------------------------------------------------


def autocomplete(
    profile: Any,                                          # CustomerProfile
    questions: Iterable[QuestionnaireQuestion],
    records: Iterable[RegulationRecord],
    posture_report: Any,                                   # PostureReport
    templates: Iterable[DisclosureTemplate] = (),
    inputs: Optional[dict[str, str]] = None,
) -> AutocompleteReport:
    """
    Draft answers for every active question against this customer's posture.
    """
    inputs = inputs or {}
    records_by_id = {r.id: r for r in records}
    templates_by_id = {t.id: t for t in templates}

    # Index posture by record_id for fast lookup.
    posture_index: dict[str, Any] = {}
    for m in (posture_report.in_force or []) + (posture_report.upcoming or []):
        posture_index[m.record.id] = m

    answers: list[QuestionAnswer] = []
    for q in questions:
        if q.question_status != QuestionStatus.ACTIVE.value:
            continue

        rendered, citations, gaps = _render_answer(
            q, profile, posture_index, templates_by_id, records_by_id, inputs,
        )

        # Counsel-review propagates from the question itself OR from any cited record.
        counsel_required = (
            q.counsel_review_status == CounselReviewStatus.PENDING_OUTSIDE_COUNSEL.value
            or any(
                records_by_id.get(rid) and records_by_id[rid].requires_counsel_review
                for rid in citations
            )
        )

        confidence = _score_confidence(q, rendered, citations, gaps, records_by_id, posture_index)

        answers.append(QuestionAnswer(
            question_id=q.id,
            canonical_text=q.canonical_text,
            category=q.category,
            answer_text=rendered,
            confidence=confidence,
            citations=citations,
            gaps=gaps,
            counsel_review_required=counsel_required,
            counsel_review_status=q.counsel_review_status,
        ))

    summary = {c.value: 0 for c in Confidence}
    for a in answers:
        summary[a.confidence.value] += 1

    counsel_escalations = [a for a in answers if a.counsel_review_required]

    DISCLAIMER = (
        "These autocompleted answers are not legal advice. They are drafts based on "
        "the customer's reported posture and Celias's regulatory map. Customers must "
        "have outside counsel review answers before submitting them to a hospital, "
        "regulator, or any third party. Items flagged for counsel review require "
        "escalation. Celias AI carries E&O coverage but the customer remains the "
        "legally responsible party."
    )

    return AutocompleteReport(
        profile_id=profile.id,
        customer_short_name=profile.customer_short_name,
        answers=answers,
        summary_by_confidence=summary,
        counsel_escalations=counsel_escalations,
        disclaimer=DISCLAIMER,
    )
