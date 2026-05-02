"""
Celias AI — Hospital Governance Committee Evaluator (V3 Module, hospital side).

Pairs with src/governance.py (vendor-side pack generator). This module is the
*hospital's* tool: a committee policy + evaluation engine that scores any
vendor's posture report against the committee's thresholds, computes CHAI
coverage, and emits a recommendation.

V3 thesis: hospitals adopt Celias as their evaluation surface; vendors must
produce Celias posture reports to be reviewable. Schema is canonical in
/build/schema/hospital_evaluator.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Iterable, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import CareSetting, CounselReviewStatus, Jurisdiction
from .posture import PostureReport, Severity


# --- Enums ---------------------------------------------------------------


class EvaluatorStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    DRAFT = "draft"


class DecisionRecommendation(str, Enum):
    APPROVED = "approved"
    CONDITIONAL = "conditional"
    DECLINED = "declined"


class ChaiCriterion(str, Enum):
    USEFUL_SAFE = "useful-safe"
    EQUITABLE = "equitable"
    RELIABLE = "reliable"
    EFFECTIVE = "effective"
    TRANSPARENT = "transparent"
    ACCOUNTABLE = "accountable"
    PRIVACY_PRESERVING = "privacy-preserving"


class ChaiCoverage(str, Enum):
    COVERED = "covered"
    PARTIAL = "partial"
    NOT_COVERED = "not-covered"
    NOT_APPLICABLE = "not-applicable"


# --- Models --------------------------------------------------------------


class DecisionThresholds(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approve_max_critical: int = 0
    approve_max_high: int = 2
    conditional_max_critical: int = 1
    conditional_max_high: int = 5
    max_weighted_risk_score: float = 50.0


class HospitalEvaluator(BaseModel):
    """A hospital AI governance committee with its own evaluation policy."""
    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    id: str = Field(..., pattern=r"^[a-z]+(-[a-z0-9]+)+$")
    version: str = Field(..., pattern=r"^\d+\.\d+\.\d+$")
    evaluator_status: EvaluatorStatus
    committee_name: str
    hospital_system: str
    committee_chair: str

    category_weights: dict[str, float] = Field(...)
    decision_thresholds: DecisionThresholds
    required_artifacts: list[str] = Field(default_factory=list)
    prohibited_marketing_terms_extra: list[str] = Field(default_factory=list)
    custom_questions_ids: list[str] = Field(default_factory=list)
    chai_alignment_required: bool

    operating_jurisdictions: list[Jurisdiction] = Field(..., min_length=1)
    care_settings_served: list[CareSetting] = Field(..., min_length=1)
    patient_populations: list[str] = Field(default_factory=list)

    counsel_review_status: CounselReviewStatus = CounselReviewStatus.PENDING_OUTSIDE_COUNSEL
    counsel_reviewer: str
    created_at: datetime
    tags: list[str] = Field(default_factory=list)
    disclaimer_text: str

    @field_validator("category_weights")
    @classmethod
    def _weights_sum_close_to_one(cls, v: dict[str, float]) -> dict[str, float]:
        s = sum(v.values())
        if not (0.95 <= s <= 1.05):
            raise ValueError(f"category_weights must sum to ~1.0; got {s:.3f}")
        return v


# --- Result types --------------------------------------------------------


@dataclass
class CategoryBreakdown:
    category: str
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    gap_count: int = 0
    weight: float = 0.0
    weighted_score: float = 0.0


@dataclass
class ChaiCoverageItem:
    criterion: str
    coverage: str
    rationale: str
    supporting_evidence: list[str] = field(default_factory=list)


@dataclass
class VendorEvaluationResult:
    evaluator_id: str
    vendor_profile_id: str
    evaluated_at: str
    weighted_risk_score: float
    category_breakdown: list[CategoryBreakdown]
    chai_coverage: list[ChaiCoverageItem]
    decision_recommendation: str
    decision_rationale: str
    conditions: list[str]
    escalations: list[str]
    counsel_review_required: bool
    expires_at: date
    disclaimer: str


@dataclass
class CrossVendorComparison:
    evaluator_id: str
    generated_at: str
    vendors: list[str]
    by_category: dict[str, list[float]]
    overall_scores: list[float]
    recommendations: list[str]
    disclaimer: str


# --- Severity scoring constants -----------------------------------------


_SEVERITY_POINTS = {
    Severity.CRITICAL.value: 25.0,
    Severity.HIGH.value: 10.0,
    Severity.MEDIUM.value: 4.0,
    Severity.LOW.value: 1.0,
}
_GAP_PENALTY = 3.0


# --- CHAI mapping --------------------------------------------------------


def _evaluate_chai(
    posture: PostureReport,
    submitted_artifacts: dict[str, Any],
) -> list[ChaiCoverageItem]:
    """Map vendor posture + submitted artifacts onto CHAI assurance criteria."""
    has_clinical_oversight = any(
        m.record.requirement_category == "clinician-attestation"
        and m.obligations_with_evidence
        for m in posture.in_force
    )
    has_bias_report = "bias-subgroup-report" in submitted_artifacts
    has_model_card = "model-card" in submitted_artifacts
    has_audit_log_evidence = any(
        "audit" in og.obligation.lower()
        for m in posture.in_force
        for og in m.obligations_with_evidence
    )
    has_baa = any(
        "baa" in og.obligation.lower() or "business associate" in og.obligation.lower()
        for m in posture.in_force
        for og in m.obligations_with_evidence
    )

    items = [
        ChaiCoverageItem(
            criterion=ChaiCriterion.USEFUL_SAFE.value,
            coverage=ChaiCoverage.COVERED.value if has_clinical_oversight else ChaiCoverage.PARTIAL.value,
            rationale=("Clinician oversight controls evidenced in posture"
                       if has_clinical_oversight
                       else "Clinical decision role declared but no evidenced oversight controls"),
            supporting_evidence=["posture: clinician-attestation"] if has_clinical_oversight else [],
        ),
        ChaiCoverageItem(
            criterion=ChaiCriterion.EQUITABLE.value,
            coverage=ChaiCoverage.COVERED.value if has_bias_report else ChaiCoverage.NOT_COVERED.value,
            rationale=("Bias subgroup report submitted"
                       if has_bias_report
                       else "No bias subgroup report on file"),
            supporting_evidence=["submitted: bias-subgroup-report"] if has_bias_report else [],
        ),
        ChaiCoverageItem(
            criterion=ChaiCriterion.RELIABLE.value,
            coverage=ChaiCoverage.COVERED.value if has_model_card else ChaiCoverage.PARTIAL.value,
            rationale=("Model card with performance metrics submitted"
                       if has_model_card
                       else "No model card; performance metrics not separately submitted"),
            supporting_evidence=["submitted: model-card"] if has_model_card else [],
        ),
        ChaiCoverageItem(
            criterion=ChaiCriterion.EFFECTIVE.value,
            coverage=ChaiCoverage.PARTIAL.value if has_model_card else ChaiCoverage.NOT_COVERED.value,
            rationale=("Validation methodology in model card; outcome data not separately submitted"
                       if has_model_card
                       else "No model card; effectiveness cannot be assessed"),
        ),
        ChaiCoverageItem(
            criterion=ChaiCriterion.TRANSPARENT.value,
            coverage=ChaiCoverage.COVERED.value if has_model_card else ChaiCoverage.NOT_COVERED.value,
            rationale=("ONC HTI-1 source-attribute model card submitted"
                       if has_model_card
                       else "No source-attribute documentation submitted"),
        ),
        ChaiCoverageItem(
            criterion=ChaiCriterion.ACCOUNTABLE.value,
            coverage=ChaiCoverage.COVERED.value if has_audit_log_evidence else ChaiCoverage.PARTIAL.value,
            rationale=("Audit log evidence in posture"
                       if has_audit_log_evidence
                       else "Audit log capability declared; no evidenced controls"),
        ),
        ChaiCoverageItem(
            criterion=ChaiCriterion.PRIVACY_PRESERVING.value,
            coverage=ChaiCoverage.COVERED.value if has_baa else ChaiCoverage.NOT_COVERED.value,
            rationale=("BAA + subprocessor BAA evidence in posture"
                       if has_baa
                       else "No HIPAA BAA evidence — privacy criterion not met"),
            supporting_evidence=["posture: HIPAA BAA"] if has_baa else [],
        ),
    ]
    return items


# --- Main evaluation entry point ----------------------------------------


def evaluate_vendor(
    evaluator: HospitalEvaluator,
    posture: PostureReport,
    vendor_profile_id: str,
    submitted_artifacts: Optional[dict[str, Any]] = None,
    custom_question_answers: Optional[list[dict]] = None,
) -> VendorEvaluationResult:
    """Evaluate one vendor against one committee."""
    submitted_artifacts = submitted_artifacts or {}

    # Per-category severity counts and weighted score
    breakdown_map: dict[str, CategoryBreakdown] = {}
    for matched in posture.in_force:
        cat = matched.record.requirement_category
        if cat not in breakdown_map:
            breakdown_map[cat] = CategoryBreakdown(
                category=cat,
                weight=evaluator.category_weights.get(cat, 0.0),
            )
        b = breakdown_map[cat]
        sev = matched.severity.value if hasattr(matched.severity, "value") else matched.severity
        if sev == Severity.CRITICAL.value:
            b.critical += 1
        elif sev == Severity.HIGH.value:
            b.high += 1
        elif sev == Severity.MEDIUM.value:
            b.medium += 1
        elif sev == Severity.LOW.value:
            b.low += 1
        b.gap_count += len(matched.obligations_without_evidence)

    for b in breakdown_map.values():
        raw = (
            _SEVERITY_POINTS[Severity.CRITICAL.value] * b.critical
            + _SEVERITY_POINTS[Severity.HIGH.value] * b.high
            + _SEVERITY_POINTS[Severity.MEDIUM.value] * b.medium
            + _SEVERITY_POINTS[Severity.LOW.value] * b.low
            + _GAP_PENALTY * b.gap_count
        )
        b.weighted_score = raw * b.weight

    weighted_risk_score = sum(b.weighted_score for b in breakdown_map.values())
    category_breakdown = sorted(breakdown_map.values(), key=lambda x: -x.weighted_score)

    chai_coverage = (
        _evaluate_chai(posture, submitted_artifacts)
        if evaluator.chai_alignment_required else []
    )

    total_critical = sum(b.critical for b in category_breakdown)
    total_high = sum(b.high for b in category_breakdown)
    missing_artifacts = [a for a in evaluator.required_artifacts if a not in submitted_artifacts]
    chai_blockers = [
        c.criterion for c in chai_coverage if c.coverage == ChaiCoverage.NOT_COVERED.value
    ] if evaluator.chai_alignment_required else []

    fires_marketing_flag = any(
        f.jurisdiction in evaluator.operating_jurisdictions
        or f.jurisdiction == Jurisdiction.US_FEDERAL.value
        for f in posture.marketing_flags
    )
    counsel_review_required = bool(posture.counsel_escalations)

    conditions: list[str] = []
    escalations: list[str] = [
        f"Counsel review required: {m.record.statute_short_name} ({m.record.id})"
        for m in posture.counsel_escalations
    ]

    t = evaluator.decision_thresholds
    if (
        fires_marketing_flag
        or total_critical > t.conditional_max_critical
        or weighted_risk_score > t.max_weighted_risk_score * 1.5
    ):
        recommendation = DecisionRecommendation.DECLINED.value
        rationale = (
            f"Recommendation: DECLINED. "
            f"{'Marketing-flag fires in committee jurisdictions. ' if fires_marketing_flag else ''}"
            f"{total_critical} critical findings (committee allows up to {t.conditional_max_critical}). "
            f"Weighted risk score {weighted_risk_score:.1f} (committee max {t.max_weighted_risk_score:.1f})."
        )
    elif (
        missing_artifacts
        or chai_blockers
        or total_critical > t.approve_max_critical
        or total_high > t.approve_max_high
        or weighted_risk_score > t.max_weighted_risk_score
    ):
        recommendation = DecisionRecommendation.CONDITIONAL.value
        if missing_artifacts:
            conditions.append(f"Submit required artifacts: {', '.join(missing_artifacts)}")
        if chai_blockers:
            conditions.append(f"Provide evidence for CHAI criteria: {', '.join(chai_blockers)}")
        if total_critical > t.approve_max_critical:
            conditions.append(
                f"Remediate critical findings; {total_critical} present, committee allows up to "
                f"{t.approve_max_critical} for approved status"
            )
        if total_high > t.approve_max_high:
            conditions.append(
                f"Reduce high-severity findings; {total_high} present, committee allows up to "
                f"{t.approve_max_high} for approved status"
            )
        rationale = (
            f"Recommendation: CONDITIONAL on {len(conditions)} item(s). "
            f"Weighted risk score {weighted_risk_score:.1f} (committee threshold {t.max_weighted_risk_score:.1f})."
        )
    else:
        recommendation = DecisionRecommendation.APPROVED.value
        rationale = (
            f"Recommendation: APPROVED. {total_critical} critical, {total_high} high; "
            f"weighted risk score {weighted_risk_score:.1f} within committee threshold "
            f"({t.max_weighted_risk_score:.1f}). All required artifacts submitted; "
            f"CHAI coverage {'complete' if not chai_blockers else 'incomplete (informational only)'}."
        )

    today = datetime.now(tz=timezone.utc).date()
    try:
        expires_at = date(today.year + 1, today.month, today.day)
    except ValueError:
        expires_at = date(today.year + 1, today.month, today.day - 1)

    return VendorEvaluationResult(
        evaluator_id=evaluator.id,
        vendor_profile_id=vendor_profile_id,
        evaluated_at=datetime.now(tz=timezone.utc).isoformat(),
        weighted_risk_score=weighted_risk_score,
        category_breakdown=category_breakdown,
        chai_coverage=chai_coverage,
        decision_recommendation=recommendation,
        decision_rationale=rationale,
        conditions=conditions,
        escalations=escalations,
        counsel_review_required=counsel_review_required,
        expires_at=expires_at,
        disclaimer=(
            "This evaluation is generated by Celias AI from the vendor's posture report and "
            "submitted artifacts. The recommendation is advisory only — the governance "
            "committee makes the final decision and remains the legally responsible party. "
            "Items flagged for counsel review must be escalated before committee vote."
        ),
    )


def compare_vendors(
    evaluator: HospitalEvaluator,
    evaluations: Iterable[VendorEvaluationResult],
) -> CrossVendorComparison:
    """Side-by-side comparison across multiple vendor evaluations."""
    eval_list = list(evaluations)
    vendor_ids = [e.vendor_profile_id for e in eval_list]
    overall_scores = [e.weighted_risk_score for e in eval_list]
    recommendations = [e.decision_recommendation for e in eval_list]

    all_categories: set[str] = set()
    for e in eval_list:
        for b in e.category_breakdown:
            all_categories.add(b.category)

    by_category: dict[str, list[float]] = {}
    for cat in sorted(all_categories):
        by_category[cat] = [
            next((b.weighted_score for b in e.category_breakdown if b.category == cat), 0.0)
            for e in eval_list
        ]

    return CrossVendorComparison(
        evaluator_id=evaluator.id,
        generated_at=datetime.now(tz=timezone.utc).isoformat(),
        vendors=vendor_ids,
        by_category=by_category,
        overall_scores=overall_scores,
        recommendations=recommendations,
        disclaimer=(
            "This comparison is advisory only. Lower scores reflect lower aggregate risk per "
            "the committee's weighting policy; they do not assert clinical superiority or "
            "substitute for clinical evaluation."
        ),
    )


# --- Loader --------------------------------------------------------------


def load_evaluator_from_dict(data: dict) -> HospitalEvaluator:
    return HospitalEvaluator.model_validate(data)
