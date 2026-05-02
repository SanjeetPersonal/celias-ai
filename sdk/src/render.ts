/**
 * Render a disclosure template variant by substituting placeholder values.
 *
 * Mirrors the Python render_template logic at /build/src/disclosure.py.
 *
 * Strict semantics (matched with the Python implementation):
 *   - Missing placeholder → RenderError thrown.
 *   - Extra keys in values → ignored, surfaced as `extra_keys_ignored`.
 *   - Output exceeding character_count_max → warning (not error).
 *   - Substitution is literal {KEY} → value.
 */

import {
  DisclosureTemplate,
  RenderError,
  RenderResult,
  Variant,
} from "./types";

export function renderTemplate(
  template: DisclosureTemplate,
  variantName: string,
  values: Record<string, string>
): RenderResult {
  const variant = template.variants.find(v => v.name === variantName);
  if (!variant) {
    const available = template.variants.map(v => v.name).join(", ");
    throw new RenderError(
      `Template ${template.id} has no variant '${variantName}'. Available: ${available}`
    );
  }

  const required = new Set(variant.placeholders);
  const provided = new Set(Object.keys(values));
  const missing = [...required].filter(k => !provided.has(k));
  if (missing.length > 0) {
    throw new RenderError(
      `Template ${template.id}/${variantName} requires placeholders ` +
      `${[...required].sort().join(", ")}; missing: ${missing.sort().join(", ")}`
    );
  }

  let rendered = variant.text;
  for (const key of required) {
    // Replace literal {KEY} occurrences. We escape the key in the regex
    // since placeholder names are constrained (uppercase + underscores)
    // but defensive escaping is cheap and prevents future surprises.
    const escaped = key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const re = new RegExp(`\\{${escaped}\\}`, "g");
    rendered = rendered.replace(re, String(values[key]));
  }

  const extraKeys = [...provided].filter(k => !required.has(k)).sort();
  const warnings: string[] = [];

  if (variant.character_count_max != null) {
    if (rendered.length > variant.character_count_max) {
      warnings.push(
        `Rendered output is ${rendered.length} chars; variant max is ` +
        `${variant.character_count_max}. Consider a shorter variant.`
      );
    }
  }

  return {
    rendered_text: rendered,
    template_id: template.id,
    variant_name: variantName,
    extra_keys_ignored: extraKeys,
    warnings,
    counsel_review_status: template.counsel_review_status,
    disclaimer_text: template.disclaimer_text,
  };
}
