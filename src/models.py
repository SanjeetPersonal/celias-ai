"""
Celias AI — Regulation Record models.

The schema is canonical in /build/schema/regulation_record.md. This module is
the executable mirror. Changes here are one-way doors that propagate into every
downstream V1 module, so review schema/regulation_record.md before adding fields.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl, field_validator, ConfigDict


# --- Enums ----------------------------------------------------------------


class Jurisdiction(str, Enum):
    US_FEDERAL = "us-federal"
    US_CA = "us-ca"
    US_NY = "us-ny"
    US_TX = "us-tx"
    US_IL = "us-il"
    US_NV = "us-nv"
    US_UT = "us-ut"
    US_FL = "us-fl"
    US_MA = "us-ma"
    US_WA = "us-wa"
    US_NJ = "us-nj"


class RecordStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    STUB = "stub"
    DRAFT = "draft"


class CounselReviewStatus(str, Enum):
    """
    Whether outside counsel has actually reviewed and signed off on this content.

    `pending-outside-counsel` is the default for AI-drafted content. It DOES NOT
    block the engine from processing the record, but the CLI and Posture Engine
    output mark anything with this status as not yet customer-ready. Customers
    must obtain outside counsel review before relying on this content.

    `outside-counsel-reviewed` requires a real counsel name in `reviewer` and a
    real review date. The CLI accepts no record as `outside-counsel-reviewed`
    unless `reviewer` is something other than 'celias-bot' or 'celias-bot+counsel'.
    """
    PENDING_OUTSIDE_COUNSEL = "pending-outside-counsel"
    OUTSIDE_COUNSEL_REVIEWED = "outside-counsel-reviewed"


class VendorType(str, Enum):
    AMBIENT_SCRIBE = "ambient-scribe"
    AI_PRIOR_AUTH = "ai-prior-auth"
    MENTAL_HEALTH_AI = "mental-health-ai"
    CLINICAL_DECISION_SUPPORT = "clinical-decision-support"
    IMAGING_AI = "imaging-ai"
    CHATBOT_PATIENT_FACING = "chatbot-patient-facing"
    REVENUE_CYCLE_AI = "revenue-cycle-ai"
    ANY_HEALTHCARE_AI = "any-healthcare-ai"


class DataType(str, Enum):
    PHI = "phi"
    CLINICAL_AUDIO = "clinical-audio"
    DE_IDENTIFIED = "de-identified"
    NON_PHI_CLINICAL = "non-phi-clinical"
    CONSUMER_HEALTH = "consumer-health"


class CareSetting(str, Enum):
    INPATIENT = "inpatient"
    OUTPATIENT = "outpatient"
    TELEHEALTH = "telehealth"
    DIRECT_TO_CONSUMER = "direct-to-consumer"
    PAYER_SIDE = "payer-side"
    ANY = "any"


class RequirementCategory(str, Enum):
    DISCLOSURE = "disclosure"
    CONSENT = "consent"
    CLINICIAN_ATTESTATION = "clinician-attestation"
    AUDIT_LOG = "audit-log"
    BIAS_MONITORING = "bias-monitoring"
    DATA_HANDLING = "data-handling"
    MODEL_CARD = "model-card"
    INCIDENT_REPORTING = "incident-reporting"
    LICENSURE = "licensure"
    PROHIBITION = "prohibition"


# --- Sub-models -----------------------------------------------------------


class EnforcementAction(BaseModel):
    """A known enforcement action, settlement, or regulator guidance letter."""

    model_config = ConfigDict(extra="forbid")

    date: date
    actor: str = Field(..., description="Regulator that took action")
    target: str = Field(..., description="Regulated entity")
    summary: str
    citation_url: Optional[HttpUrl] = None


# --- Main record ----------------------------------------------------------


class RegulationRecord(BaseModel):
    """Canonical regulation record. See schema/regulation_record.md."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    # Identity
    id: str = Field(..., pattern=r"^[a-z]{2,}(-[a-z0-9]+)+$",
                    description="Format: <jurisdiction>-<short-name>-<seq>")
    version: str = Field(..., pattern=r"^\d+\.\d+\.\d+$")
    supersedes: Optional[str] = None
    record_status: RecordStatus

    # Jurisdiction & citation
    jurisdiction: Jurisdiction
    statute_short_name: str
    citation: str
    effective_date: date
    enacted_date: Optional[date] = None
    source_urls: list[HttpUrl] = Field(..., min_length=1)

    # Scope
    applies_to_vendor_types: list[VendorType] = Field(..., min_length=1)
    applies_to_data_types: list[DataType] = Field(..., min_length=1)
    applies_to_setting: list[CareSetting] = Field(..., min_length=1)
    scope_exclusions: Optional[str] = None

    # Requirement
    requirement_category: RequirementCategory
    requirement_summary: str = Field(..., max_length=400)
    requirement_detail: str
    affirmative_obligations: list[str] = Field(default_factory=list)
    prohibitions: list[str] = Field(default_factory=list)

    # Penalties & enforcement
    penalty_structure: str
    enforcement_authority: list[str] = Field(..., min_length=1)
    enforcement_history: list[EnforcementAction] = Field(default_factory=list)
    prohibited_marketing_terms: list[str] = Field(
        default_factory=list,
        description="Marketing terms this record prohibits. Word-boundary matched against customer profile marketing_terms_used.",
    )

    # Workflow hooks (populated by downstream modules)
    disclosure_template_ids: list[str] = Field(default_factory=list)
    questionnaire_question_ids: list[str] = Field(default_factory=list)
    posture_engine_tags: list[str] = Field(default_factory=list)

    # Interpretation & counsel
    interpretation_notes: Optional[str] = None
    requires_counsel_review: bool
    disclaimer_text: str
    open_questions: list[str] = Field(default_factory=list)

    # Metadata
    created_at: datetime
    last_reviewed: date
    next_review_due: date
    reviewer: str
    counsel_review_status: CounselReviewStatus = Field(
        default=CounselReviewStatus.PENDING_OUTSIDE_COUNSEL,
        description="Whether outside counsel has actually reviewed this record.",
    )
    tags: list[str] = Field(default_factory=list)

    @field_validator("counsel_review_status")
    @classmethod
    def _enforce_reviewer_authority(cls, v, info):
        """
        Records claiming `outside-counsel-reviewed` must have a real counsel
        name in `reviewer` — not a Celias-bot placeholder.
        """
        if v == CounselReviewStatus.OUTSIDE_COUNSEL_REVIEWED.value or v == CounselReviewStatus.OUTSIDE_COUNSEL_REVIEWED:
            reviewer = info.data.get("reviewer", "")
            if reviewer and reviewer.lower().startswith("celias-bot"):
                raise ValueError(
                    f"Record claims counsel_review_status='outside-counsel-reviewed' but reviewer "
                    f"is '{reviewer}'. Outside-counsel-reviewed records must have a real "
                    f"counsel name in the reviewer field."
                )
        return v

    # --- Validators ---

    @field_validator("affirmative_obligations", "prohibitions")
    @classmethod
    def _strip_strings(cls, v: list[str]) -> list[str]:
        return [s.strip() for s in v if s and s.strip()]

    @field_validator("source_urls")
    @classmethod
    def _coerce_urls_to_strings(cls, v):
        # We accept both strings and HttpUrls in JSON; pydantic coerces, but we
        # keep this hook for future normalization.
        return v


STANDARD_DISCLAIMER = (
    "This record surfaces regulatory obligations and is not legal advice. "
    "Customers must engage qualified counsel to review and approve any "
    "interpretation before relying on it. Celias AI carries E&O coverage "
    "but the customer remains the legally responsible party."
)
