"""
Celias AI — CustomerProfile model.

A CustomerProfile describes a single Celias customer (a healthcare AI vendor)
in enough detail that the Posture Engine can match them against the Living
Regulatory Map. Schema is canonical in /build/schema/customer_profile.md.

The vocabulary (vendor types, data types, jurisdictions, settings) is shared
with RegulationRecord by design — the shared enums ARE the matcher.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from .models import (
    CareSetting,
    DataType,
    Jurisdiction,
    VendorType,
)


# --- Enums (profile-specific) ---------------------------------------------


class ProfileStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    DRAFT = "draft"


class PHIHandlingBasis(str, Enum):
    BUSINESS_ASSOCIATE_WITH_BAA = "business-associate-with-baa"
    DIRECT_TO_CONSUMER_NO_BAA = "direct-to-consumer-no-baa"
    DE_IDENTIFIED_ONLY = "de-identified-only"
    NO_PHI = "no-phi"
    MIXED = "mixed"


class TargetCustomerType(str, Enum):
    COVERED_ENTITY_HOSPITAL = "covered-entity-hospital"
    COVERED_ENTITY_CLINIC = "covered-entity-clinic"
    COVERED_ENTITY_PAYER = "covered-entity-payer"
    COVERED_ENTITY_PHYSICIAN_PRACTICE = "covered-entity-physician-practice"
    DIRECT_TO_CONSUMER = "direct-to-consumer"
    BUSINESS_ASSOCIATE_AS_CUSTOMER = "business-associate-as-customer"
    GOVERNMENT = "government"


class ClinicalDecisionRole(str, Enum):
    FINAL_DECISION_MAKER = "final-decision-maker"
    RECOMMENDATION_REQUIRED_REVIEW = "recommendation-with-required-clinician-review"
    RECOMMENDATION_OPTIONAL_REVIEW = "recommendation-with-optional-clinician-review"
    INFORMATIONAL_ONLY = "informational-only"
    NO_CLINICAL_CONTENT = "no-clinical-content"


class EngagementStage(str, Enum):
    DISCOVERY = "discovery"
    DESIGN_PARTNER = "design-partner"
    PAID_PILOT = "paid-pilot"
    PAID_PRODUCTION = "paid-production"
    CHURNED = "churned"


# --- Sub-models -----------------------------------------------------------


class Subprocessor(BaseModel):
    """A subprocessor that touches PHI on the customer's behalf."""
    model_config = ConfigDict(extra="forbid")

    name: str
    role: str = Field(..., description="What they do, e.g. 'cloud infra,' 'foundation model API'")
    baa_status: str = Field(..., description="'signed', 'pending', 'not-required', or specific note")
    notes: Optional[str] = None


class Control(BaseModel):
    """
    A self-reported control on a CustomerProfile.

    `verified` distinguishes Celias/counsel-confirmed controls from
    customer self-attestation. The Posture Engine treats them differently:
    counsel-review-required obligations cannot be marked covered by
    claimed-only controls.
    """
    model_config = ConfigDict(extra="forbid")

    claim: str = Field(..., min_length=1)
    verified: bool
    verification_evidence: Optional[str] = None
    evidence_urls: list[HttpUrl] = Field(default_factory=list)


# --- Main profile ---------------------------------------------------------


class CustomerProfile(BaseModel):
    """A single Celias customer profile. See schema/customer_profile.md."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    # Identity
    id: str = Field(..., pattern=r"^[a-z0-9]+(-[a-z0-9]+)+$")
    version: str = Field(..., pattern=r"^\d+\.\d+\.\d+$")
    supersedes: Optional[str] = None
    profile_status: ProfileStatus
    customer_name: str
    customer_short_name: str

    # Product
    product_name: str
    product_description: str
    vendor_types: list[VendorType] = Field(..., min_length=1)
    ai_behavior_summary: str

    # Data flows
    data_types_handled: list[DataType] = Field(..., min_length=1)
    phi_handling_basis: PHIHandlingBasis
    subprocessors_with_phi: list[Subprocessor] = Field(default_factory=list)
    phi_used_for_training: bool
    phi_training_basis: Optional[str] = None

    # Geography & customer base
    operating_jurisdictions: list[Jurisdiction] = Field(..., min_length=1)
    target_customer_types: list[TargetCustomerType] = Field(..., min_length=1)
    care_settings: list[CareSetting] = Field(..., min_length=1)

    # Decision posture
    clinical_decision_role: ClinicalDecisionRole
    patient_facing: bool
    marketing_terms_used: list[str] = Field(default_factory=list)

    # Self-reported controls
    current_controls: list[Control] = Field(default_factory=list)

    # Workflow
    engagement_stage: EngagementStage
    last_assessed: date
    next_assessment_due: date

    # Metadata
    created_at: datetime
    created_by: str
    tags: list[str] = Field(default_factory=list)
    notes: Optional[str] = None

    # --- Validators ---

    @field_validator("vendor_types")
    @classmethod
    def _no_vendor_wildcards(cls, v):
        """`any-healthcare-ai` is a wildcard reserved for RegulationRecord scope. Customers must declare their actual vendor type(s)."""
        wildcards = {"any-healthcare-ai"}
        bad = [x for x in v if (x.value if hasattr(x, "value") else x) in wildcards]
        if bad:
            raise ValueError(
                f"vendor_types may not include wildcard value(s) {bad}. "
                f"Wildcards are reserved for RegulationRecord scope. Declare the customer's actual vendor type."
            )
        return v

    @field_validator("care_settings")
    @classmethod
    def _no_setting_wildcards(cls, v):
        """`any` is a wildcard reserved for RegulationRecord scope. Customers must declare their actual setting(s)."""
        wildcards = {"any"}
        bad = [x for x in v if (x.value if hasattr(x, "value") else x) in wildcards]
        if bad:
            raise ValueError(
                f"care_settings may not include wildcard value(s) {bad}. "
                f"Wildcards are reserved for RegulationRecord scope. Declare the customer's actual care setting(s)."
            )
        return v
