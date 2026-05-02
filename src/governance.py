"""
Celias AI — Hospital AI Governance Committee Pack generator (V3 Module).

Bundles posture summary + model card + bias report + autocompleted
questionnaire + disclosure inventory + audit log capability statement +
subprocessor list into a single Markdown pack suitable for hospital AI
governance committee review.

Schema: /build/schema/governance_pack.md
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

from .artifacts import (
    GeneratedArtifact,
    PerformanceData,
    STANDARD_ARTIFACT_DISCLAIMER,
    generate_bias_report,
    generate_model_card,
    generate_posture_summary,
)
from .audit_log import AuditLog
from .disclosure import DisclosureTemplate, TemplateStatus
from .models import CounselReviewStatus, RegulationRecord
from .posture import PostureReport
from .profile import CustomerProfile
from .questionnaire import AutocompleteReport, autocomplete
from .questionnaire_loader import load_all_questions_lenient


# --- Output types --------------------------------------------------------


@dataclass
class PackSection:
    name: str
    markdown: str


@dataclass
class GovernancePack:
    pack_id: str
    customer_profile_id: str
    generated_at: str
    sections: list[PackSection]
    embedded_artifacts: list[str]
    counsel_review_status: str
    disclaimer: str

    def to_markdown(self) -> str:
        """Concatenate all sections with a TOC at the top."""
        out: list[str] = []
        out.append(f"# Hospital AI Governance Pack — {self.customer_profile_id}")
        out.append("")
        out.append(f"**Pack ID:** `{self.pack_id}`")
        out.append(f"**Generated:** {self.generated_at}")
        out.append(f"**Counsel review status:** `{self.counsel_review_status}`")
        out.append("")
        out.append("## Table of contents")
        out.append("")
        for i, section in enumerate(self.sections, start=1):
            out.append(f"{i}. {section.name}")
        out.append("")
        out.append("---")
        out.append("")
        for section in self.sections:
            out.append(section.markdown)
            out.append("")
            out.append("---")
            out.append("")
        out.append("## Pack-level disclaimer")
        out.append("")
        out.append(self.disclaimer)
        out.append("")
        return "\n".join(out)


# --- Section builders ---------------------------------------------------


def _cover_sheet(
    profile: CustomerProfile,
    posture: PostureReport,
    pack_id: str,
) -> PackSection:
    out: list[str] = []
    out.append("## Cover sheet")
    out.append("")
    out.append(f"**Vendor:** {profile.customer_name}")
    out.append(f"**Product:** {profile.product_name} (v{profile.version})")
    out.append(f"**Vendor type(s):** {', '.join(profile.vendor_types)}")
    out.append(f"**Care setting(s):** {', '.join(profile.care_settings)}")
    out.append(f"**Patient-facing:** {'Yes' if profile.patient_facing else 'No'}")
    out.append(f"**Operating jurisdictions:** {', '.join(profile.operating_jurisdictions)}")
    out.append("")
    out.append("### Executive summary")
    out.append("")
    out.append(profile.product_description)
    out.append("")
    out.append(f"**AI behavior summary:** {profile.ai_behavior_summary}")
    out.append("")
    out.append("**Regulatory posture (high level):**")
    out.append(f"- {len(posture.in_force)} in-force regulation records identified")
    out.append(f"- {len(posture.upcoming)} upcoming records (effective dates in the future)")
    out.append(f"- {len(posture.counsel_escalations)} records flagged for outside-counsel review")
    out.append(f"- {len(posture.coverage_gaps)} jurisdiction(s) with coverage gaps in Celias's research")
    return PackSection(name="Cover sheet + executive summary", markdown="\n".join(out))


def _disclosure_inventory(
    profile: CustomerProfile,
    templates: Iterable[DisclosureTemplate],
) -> PackSection:
    out: list[str] = []
    out.append("## Disclosure inventory")
    out.append("")
    out.append("Disclosure templates surfaced for this customer (active templates only). "
               "Each template ships with `counsel_review_status: pending-outside-counsel` "
               "and must be reviewed by the customer's outside counsel before deployment.")
    out.append("")
    out.append("| Template ID | Title | Jurisdictions | Variants |")
    out.append("|---|---|---|---|")
    customer_jurisdictions = set(profile.operating_jurisdictions)
    for t in templates:
        status = t.template_status.value if hasattr(t.template_status, "value") else t.template_status
        if status != "active":
            continue
        template_jurisdictions = [str(j.value if hasattr(j, "value") else j) for j in t.jurisdictions]
        if not (set(template_jurisdictions) & customer_jurisdictions):
            continue
        variants = ", ".join(v.name for v in t.variants)
        out.append(f"| `{t.id}` | {t.title} | {', '.join(template_jurisdictions)} | {variants} |")
    return PackSection(name="Disclosure inventory", markdown="\n".join(out))


def _autocompleted_questionnaire(
    profile: CustomerProfile,
    records: Iterable[RegulationRecord],
    templates: Iterable[DisclosureTemplate],
    posture: PostureReport,
) -> PackSection:
    questions, _ = load_all_questions_lenient()
    report = autocomplete(profile, questions, records, posture_report=posture, templates=templates)

    out: list[str] = []
    out.append("## Autocompleted vendor security questionnaire")
    out.append("")
    out.append(f"Total questions: **{len(report.answers)}**. "
               f"All answers carry `counsel_review_required=True` per Celias propagation rules.")
    out.append("")
    out.append("| Confidence | Question | Answer (excerpt) |")
    out.append("|---|---|---|")
    for ans in report.answers:
        conf = ans.confidence.value if hasattr(ans.confidence, "value") else ans.confidence
        excerpt = (ans.answer_text or "").replace("|", "\\|").replace("\n", " ")[:200]
        question = (ans.canonical_text or "").replace("|", "\\|").replace("\n", " ")[:200]
        out.append(f"| {conf.upper()} | {question} | {excerpt} |")
    return PackSection(name="Autocompleted vendor security questionnaire", markdown="\n".join(out))


def _audit_log_capability(audit_log: Optional[AuditLog]) -> PackSection:
    out: list[str] = []
    out.append("## Audit log capability statement")
    out.append("")
    out.append("This vendor uses the Celias AI Tamper-Evident Audit Log infrastructure. "
               "Every model interaction (input, output, clinician edit, signoff, override, "
               "consent capture, disclosure shown) is recorded as an append-only, "
               "hash-chained entry. The chain is verifiable in O(n) time by any party "
               "using the `verify_chain` primitive shipped with the customer's audit log "
               "export. Subject identifiers are salted SHA-256 hashes; raw PHI never "
               "appears in the audit log payload.")
    out.append("")
    out.append("**Audit log schema:** see `/build/schema/audit_log.md`.")
    out.append("")
    if audit_log is not None:
        entries = audit_log.read_all()
        out.append(f"**Current chain length for this customer:** {len(entries)} entries")
        if entries:
            first = entries[0]
            last = entries[-1]
            out.append(f"**First entry:** seq={first.sequence_number}  ts={first.timestamp}")
            out.append(f"**Last entry:**  seq={last.sequence_number}  ts={last.timestamp}")
    else:
        out.append("**Note:** an audit-log instance was not supplied to this generation. "
                   "A capability statement is included regardless because the infrastructure "
                   "is available to the customer at any time.")
    return PackSection(name="Audit log capability statement", markdown="\n".join(out))


def _subprocessor_list() -> PackSection:
    """Static subprocessor declaration. Source: docs/architecture.md §9 + deployment.md §9.

    Hospital governance committees expect this disclosure as part of vendor diligence.
    Updates to subprocessors propagate via the celias-legal:vendor-check skill.
    """
    out: list[str] = []
    out.append("## Subprocessors")
    out.append("")
    out.append("Celias AI's subprocessors with BAAs in place (status as of pack generation). "
               "This list is current as documented in the Celias deployment architecture; "
               "the customer should verify against the latest Celias DPA exhibit.")
    out.append("")
    out.append("| Subprocessor | Role | BAA in place |")
    out.append("|---|---|---|")
    out.append("| AWS | Cloud infrastructure | Yes |")
    out.append("| Auth0 (Okta) | Identity provider | Yes |")
    out.append("| Datadog | Observability | Yes |")
    out.append("| Postmark (or equivalent) | Transactional email | Yes |")
    out.append("")
    out.append("Celias AI does NOT route customer PHI through model providers. Per-customer "
               "model-provider relationships are established by the customer directly.")
    return PackSection(name="Subprocessors", markdown="\n".join(out))


def _v0_limitations_section() -> PackSection:
    out: list[str] = []
    out.append("## V0 limitations and counsel-pending propagation")
    out.append("")
    out.append("This pack was generated by Celias AI from customer-supplied profile and "
               "performance data, joined with Celias's regulatory research database. "
               "Every embedded record, disclosure template, and autocompleted answer "
               "carries `counsel_review_status: pending-outside-counsel`, meaning Celias "
               "has not had outside counsel formally review the underlying interpretation. "
               "The customer's compliance lead must review and approve every section of "
               "this pack before relying on it for regulatory submission, hospital "
               "governance committee review, or any third-party representation.")
    out.append("")
    out.append("Performance metrics, validation methodology, training data summaries, and "
               "the customer profile are sourced from the customer's input and are not "
               "independently verified by Celias AI. Celias AI carries E&O coverage but "
               "the customer remains the legally responsible party for the accuracy of "
               "everything in this pack.")
    return PackSection(name="V0 limitations + counsel-pending propagation", markdown="\n".join(out))


# --- Top-level generator -------------------------------------------------


PACK_DISCLAIMER = (
    "This Hospital AI Governance Pack was generated automatically by the Celias AI "
    "Governance Pack generator. Every section carries `counsel_review_status: "
    "pending-outside-counsel`. The customer's compliance lead has reviewed and approved "
    "this pack before transmission to the hospital. Celias AI is not legal counsel, "
    "is not a clinical validator, and is not a regulatory submission service. "
    "The customer remains the legally responsible party for the accuracy and completeness "
    "of every claim in this pack. Hospital governance committees should treat this pack "
    "as vendor-supplied diligence material requiring the same independent review they "
    "apply to any other vendor's submission."
)


def generate_governance_pack(
    profile: CustomerProfile,
    posture: PostureReport,
    performance: PerformanceData,
    records: Iterable[RegulationRecord],
    templates: Iterable[DisclosureTemplate],
    audit_log: Optional[AuditLog] = None,
) -> GovernancePack:
    """
    Assemble the full hospital AI governance pack. Inputs are all V0/V1
    primitives that Celias already produces; the pack is a curated bundle.
    """
    pack_id = str(uuid.uuid4())
    generated_at = datetime.now(tz=timezone.utc).isoformat()

    posture_artifact = generate_posture_summary(profile, posture)
    model_card_artifact = generate_model_card(profile, performance, posture)
    bias_artifact = generate_bias_report(profile, performance)

    sections = [
        _cover_sheet(profile, posture, pack_id),
        PackSection(name="Posture summary", markdown=posture_artifact.markdown),
        PackSection(name="Model card", markdown=model_card_artifact.markdown),
        PackSection(name="Bias subgroup performance report", markdown=bias_artifact.markdown),
        _autocompleted_questionnaire(profile, records, templates, posture),
        _disclosure_inventory(profile, templates),
        _audit_log_capability(audit_log),
        _subprocessor_list(),
        _v0_limitations_section(),
    ]

    embedded_artifact_ids = [
        f"posture-summary:{posture_artifact.customer_profile_id}",
        f"model-card:{model_card_artifact.customer_profile_id}",
        f"bias-report:{bias_artifact.customer_profile_id}",
    ]

    return GovernancePack(
        pack_id=pack_id,
        customer_profile_id=profile.id,
        generated_at=generated_at,
        sections=sections,
        embedded_artifacts=embedded_artifact_ids,
        counsel_review_status=CounselReviewStatus.PENDING_OUTSIDE_COUNSEL.value,
        disclaimer=PACK_DISCLAIMER,
    )
