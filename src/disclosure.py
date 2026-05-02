"""
Celias AI — DisclosureTemplate model + rendering.

A DisclosureTemplate is a counsel-reviewed, jurisdiction-specific piece of
consent or notice copy that customers can paste into product UI. The Library
joins to the Living Regulatory Map via DisclosureTemplate.satisfies_records.

Schema is canonical in /build/schema/disclosure_template.md.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .models import CounselReviewStatus, Jurisdiction, VendorType


# --- Enums ----------------------------------------------------------------


class TemplateStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    DRAFT = "draft"


class DeliveryMedium(str, Enum):
    WEB = "web"
    EMAIL = "email"
    SMS = "sms"
    VOICE = "voice"
    PRINT = "print"
    PATIENT_PORTAL = "patient-portal"
    CLINICIAN_UI = "clinician-ui"
    APP_ONBOARDING = "app-onboarding"
    RECORDING_PRELUDE = "recording-prelude"


# --- Sub-models -----------------------------------------------------------


_PLACEHOLDER_RE = re.compile(r"\{([A-Z][A-Z0-9_]*)\}")


class Variant(BaseModel):
    """A single length/medium-targeted version of a template."""
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    placeholders: list[str] = Field(default_factory=list)
    character_count_max: Optional[int] = None

    @model_validator(mode="after")
    def _placeholders_match_text(self):
        """Declared placeholders must equal the placeholders actually in text."""
        in_text = set(_PLACEHOLDER_RE.findall(self.text))
        declared = set(self.placeholders)
        if in_text != declared:
            missing = in_text - declared
            extra = declared - in_text
            problems = []
            if missing:
                problems.append(f"placeholders in text but not declared: {sorted(missing)}")
            if extra:
                problems.append(f"placeholders declared but not in text: {sorted(extra)}")
            raise ValueError(f"Variant '{self.name}': {'; '.join(problems)}")
        return self


# --- Main template --------------------------------------------------------


class DisclosureTemplate(BaseModel):
    """A counsel-reviewed disclosure template. See schema/disclosure_template.md."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    # Identity
    id: str = Field(..., pattern=r"^[a-z]{2,}(-[a-z0-9]+)+$")
    version: str = Field(..., pattern=r"^\d+\.\d+\.\d+$")
    supersedes: Optional[str] = None
    template_status: TemplateStatus
    title: str

    # Linkage
    satisfies_records: list[str] = Field(..., min_length=1)
    jurisdictions: list[Jurisdiction] = Field(..., min_length=1)
    applicable_to_vendor_types: list[VendorType] = Field(..., min_length=1)

    # Content
    delivery_medium: list[DeliveryMedium] = Field(..., min_length=1)
    language: str = Field("en", min_length=2)
    variants: list[Variant] = Field(..., min_length=1)

    # Usage
    usage_notes: str
    when_not_to_use: str

    # Counsel
    counsel_reviewer: str
    counsel_review_date: date
    next_review_due: date
    counsel_review_status: CounselReviewStatus = Field(
        default=CounselReviewStatus.PENDING_OUTSIDE_COUNSEL,
        description="Whether real outside counsel has reviewed this template.",
    )

    # Metadata
    created_at: datetime
    tags: list[str] = Field(default_factory=list)
    disclaimer_text: str

    # --- Validators ---

    @field_validator("counsel_review_status")
    @classmethod
    def _enforce_counsel_reviewer_authority(cls, v, info):
        """`outside-counsel-reviewed` requires a real counsel name in counsel_reviewer."""
        if v == CounselReviewStatus.OUTSIDE_COUNSEL_REVIEWED.value or v == CounselReviewStatus.OUTSIDE_COUNSEL_REVIEWED:
            reviewer = info.data.get("counsel_reviewer", "")
            if reviewer and reviewer.lower().startswith("celias-bot"):
                raise ValueError(
                    f"Template claims counsel_review_status='outside-counsel-reviewed' but "
                    f"counsel_reviewer is '{reviewer}'. Outside-counsel-reviewed templates "
                    f"must have a real counsel name in the counsel_reviewer field."
                )
        return v

    # --- Lookups ---

    def get_variant(self, name: str) -> Optional[Variant]:
        for v in self.variants:
            if v.name == name:
                return v
        return None


# --- Rendering ------------------------------------------------------------


class RenderError(Exception):
    """Raised when a template cannot be rendered with the given values."""


class RenderResult(BaseModel):
    """Result of rendering a template variant."""
    model_config = ConfigDict(extra="forbid")

    rendered_text: str
    template_id: str
    variant_name: str
    extra_keys_ignored: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def render_template(
    template: DisclosureTemplate,
    variant_name: str,
    values: dict[str, str],
) -> RenderResult:
    """
    Render a template variant by substituting placeholder values.

    - Missing placeholder → RenderError.
    - Extra keys in values → ignored, surfaced as `extra_keys_ignored`.
    - Output exceeding `character_count_max` → warning (not error).
    - Substitution is literal `{KEY}` → value.
    """
    variant = template.get_variant(variant_name)
    if variant is None:
        available = [v.name for v in template.variants]
        raise RenderError(
            f"Template {template.id} has no variant '{variant_name}'. "
            f"Available: {available}"
        )

    required = set(variant.placeholders)
    provided = set(values.keys())
    missing = required - provided
    if missing:
        raise RenderError(
            f"Template {template.id}/{variant_name} requires placeholders {sorted(required)}; "
            f"missing: {sorted(missing)}"
        )

    rendered = variant.text
    for key in required:
        rendered = rendered.replace("{" + key + "}", str(values[key]))

    extra = sorted(provided - required)
    warnings: list[str] = []

    if variant.character_count_max is not None:
        if len(rendered) > variant.character_count_max:
            warnings.append(
                f"Rendered output is {len(rendered)} chars; variant max is "
                f"{variant.character_count_max}. Consider a shorter variant."
            )

    return RenderResult(
        rendered_text=rendered,
        template_id=template.id,
        variant_name=variant_name,
        extra_keys_ignored=extra,
        warnings=warnings,
    )
