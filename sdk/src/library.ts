/**
 * In-memory disclosure-template library.
 *
 * The SDK ships with a bundled snapshot of the Celias AI Disclosure Library
 * baked into /data/templates.json (a build-time export from the Python
 * /build/data/disclosures/ folder). At import time the SDK loads that snapshot
 * and provides query / find / render APIs on top of it.
 *
 * Customers who want to override the bundled snapshot (e.g., to use a
 * pre-release template, or a counsel-cleared internal version) can pass
 * a custom template list to the Library constructor.
 */

import {
  DisclosureTemplate,
  FindOptions,
  RenderResult,
  TemplateNotFoundError,
  TemplateStatus,
  VendorType,
} from "./types";
import { renderTemplate } from "./render";

export class DisclosureLibrary {
  private templates: DisclosureTemplate[];
  private byId: Map<string, DisclosureTemplate>;

  constructor(templates: DisclosureTemplate[]) {
    this.templates = templates;
    this.byId = new Map(templates.map(t => [t.id, t]));
  }

  /** Find a template by its stable ID. Throws if not found. */
  getById(id: string): DisclosureTemplate {
    const t = this.byId.get(id);
    if (!t) throw new TemplateNotFoundError(id);
    return t;
  }

  /** All templates (including drafts, superseded). Use sparingly. */
  all(): DisclosureTemplate[] {
    return [...this.templates];
  }

  /**
   * Find templates matching all provided filters.
   * Default returns only `active` templates.
   * `any-healthcare-ai` on a template's applicable_to_vendor_types is treated
   * as a wildcard that matches every vendor query.
   */
  find(opts: FindOptions = {}): DisclosureTemplate[] {
    const includeNonActive = opts.includeNonActive ?? false;
    return this.templates.filter(t => {
      if (!includeNonActive && t.template_status !== "active") return false;
      if (opts.jurisdiction && !t.jurisdictions.includes(opts.jurisdiction)) return false;
      if (opts.vendorType) {
        const wildcard = t.applicable_to_vendor_types.includes("any-healthcare-ai" as VendorType);
        const direct = t.applicable_to_vendor_types.includes(opts.vendorType);
        if (!wildcard && !direct) return false;
      }
      if (opts.medium && !t.delivery_medium.includes(opts.medium)) return false;
      if (opts.satisfiesRecord && !t.satisfies_records.includes(opts.satisfiesRecord)) return false;
      return true;
    });
  }

  /**
   * Convenience: render a template by ID + variant name.
   */
  render(
    templateId: string,
    variantName: string,
    values: Record<string, string>
  ): RenderResult {
    const t = this.getById(templateId);
    return renderTemplate(t, variantName, values);
  }

  /**
   * The most common production call: "give me the right disclosure for this
   * user's state and product." Returns a rendered string for the highest-
   * priority active template that matches.
   *
   * If multiple templates match, prefers the one whose first jurisdiction
   * matches; ties broken by template ID lexical order.
   *
   * Returns null if no matching template is found.
   */
  renderForContext(args: {
    jurisdiction: FindOptions["jurisdiction"];
    vendorType: FindOptions["vendorType"];
    medium?: FindOptions["medium"];
    variantName: string;
    values: Record<string, string>;
  }): RenderResult | null {
    const matches = this.find({
      jurisdiction: args.jurisdiction,
      vendorType: args.vendorType,
      medium: args.medium,
    });
    if (matches.length === 0) return null;
    matches.sort((a, b) => a.id.localeCompare(b.id));
    const t = matches[0];
    return this.render(t.id, args.variantName, args.values);
  }
}
