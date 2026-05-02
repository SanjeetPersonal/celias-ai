/**
 * Celias AI — Disclosure SDK type definitions.
 *
 * Schemas mirror the Python build at /build/src/disclosure.py and the
 * canonical schema spec at /build/schema/disclosure_template.md.
 */

export type Jurisdiction =
  | "us-federal"
  | "us-ca" | "us-ny" | "us-tx" | "us-il"
  | "us-nv" | "us-ut" | "us-fl" | "us-ma"
  | "us-wa" | "us-nj";

export type VendorType =
  | "ambient-scribe"
  | "ai-prior-auth"
  | "mental-health-ai"
  | "clinical-decision-support"
  | "imaging-ai"
  | "chatbot-patient-facing"
  | "revenue-cycle-ai"
  | "any-healthcare-ai";

export type DeliveryMedium =
  | "web" | "email" | "sms" | "voice" | "print"
  | "patient-portal" | "clinician-ui"
  | "app-onboarding" | "recording-prelude";

export type TemplateStatus = "active" | "superseded" | "draft";

export type CounselReviewStatus =
  | "outside-counsel-reviewed"
  | "pending-outside-counsel";

export interface Variant {
  name: string;
  text: string;
  placeholders: string[];
  character_count_max: number | null;
}

export interface DisclosureTemplate {
  id: string;
  version: string;
  supersedes: string | null;
  template_status: TemplateStatus;
  title: string;

  satisfies_records: string[];
  jurisdictions: Jurisdiction[];
  applicable_to_vendor_types: VendorType[];

  delivery_medium: DeliveryMedium[];
  language: string;
  variants: Variant[];

  usage_notes: string;
  when_not_to_use: string;

  counsel_reviewer: string;
  counsel_review_date: string;
  next_review_due: string;
  counsel_review_status: CounselReviewStatus;

  created_at: string;
  tags: string[];
  disclaimer_text: string;
}

export interface RenderResult {
  rendered_text: string;
  template_id: string;
  variant_name: string;
  extra_keys_ignored: string[];
  warnings: string[];
  /**
   * Surfaced from the underlying template. SDK consumers MUST display this
   * disclaimer when the template's counsel_review_status is "pending-outside-counsel"
   * — the Celias product carveout requires it.
   */
  counsel_review_status: CounselReviewStatus;
  disclaimer_text: string;
}

export interface FindOptions {
  jurisdiction?: Jurisdiction;
  vendorType?: VendorType;
  medium?: DeliveryMedium;
  satisfiesRecord?: string;
  /** Default false — drafts and superseded never returned by default. */
  includeNonActive?: boolean;
}

export class RenderError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "RenderError";
  }
}

export class TemplateNotFoundError extends Error {
  constructor(templateId: string) {
    super(`Template not found: ${templateId}`);
    this.name = "TemplateNotFoundError";
  }
}
