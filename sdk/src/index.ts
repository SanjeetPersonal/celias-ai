/**
 * Celias AI — Disclosure SDK.
 *
 * `npm install @celias/disclosure-sdk` and embed counsel-reviewed,
 * jurisdiction-specific disclosure copy directly into your healthcare AI
 * product. The SDK ships with the bundled Celias Disclosure Library
 * snapshot; consumers can also pass a custom template list.
 *
 * Quickstart:
 *
 *   import { createLibrary } from "@celias/disclosure-sdk";
 *
 *   const library = await createLibrary();
 *   const result = library.render(
 *     "ca-ab3030-clinical-disclaimer-001",
 *     "standard-portal",
 *     {
 *       PROVIDER_NAME: "Acme Health",
 *       CONTACT_PHONE: "555-1234",
 *       CONTACT_EMAIL: "care@acme.com",
 *     }
 *   );
 *   console.log(result.rendered_text);
 */

import { DisclosureLibrary } from "./library";
import type { DisclosureTemplate } from "./types";

export { DisclosureLibrary } from "./library";
export { renderTemplate } from "./render";
export {
  RenderError,
  TemplateNotFoundError,
} from "./types";
export type {
  CounselReviewStatus,
  DeliveryMedium,
  DisclosureTemplate,
  FindOptions,
  Jurisdiction,
  RenderResult,
  TemplateStatus,
  Variant,
  VendorType,
} from "./types";

/**
 * Create a DisclosureLibrary from the bundled snapshot.
 *
 * The snapshot is shipped as JSON inside the package at /data/templates.json.
 * In Node, this loads via fs. In browser builds, the bundler must inline the
 * JSON (Webpack/Vite handle this with a JSON import).
 */
export async function createLibrary(): Promise<DisclosureLibrary> {
  const templates = await loadBundledTemplates();
  return new DisclosureLibrary(templates);
}

/**
 * Create a DisclosureLibrary from a custom template list. Use this when:
 *   (a) you've forked the Library and maintain your own counsel-reviewed copy,
 *   (b) you're testing with synthetic templates, or
 *   (c) you want to layer pre-release templates on top of the bundled snapshot.
 */
export function createLibraryFromTemplates(templates: DisclosureTemplate[]): DisclosureLibrary {
  return new DisclosureLibrary(templates);
}

async function loadBundledTemplates(): Promise<DisclosureTemplate[]> {
  // Node-only path. Browser builds should use createLibraryFromTemplates with
  // a bundler-imported JSON list instead.
  if (typeof process === "undefined" || !process.versions?.node) {
    throw new Error(
      "createLibrary() requires Node.js. For browser usage, import the JSON " +
      "snapshot directly and pass it to createLibraryFromTemplates()."
    );
  }
  const fs = await import("fs/promises");
  const path = await import("path");
  const url = await import("url");

  // Locate the bundled snapshot relative to this compiled module file.
  //
  // The compiled file lives at one of:
  //   <pkg>/dist/cjs/index.js
  //   <pkg>/dist/esm/index.js
  // and the bundled templates ship at <pkg>/data/templates.json — so we
  // resolve "../../data/templates.json" relative to the compiled file's dir.
  //
  // Module-format awareness:
  //   CJS path: __dirname is defined at module scope. We must avoid touching
  //     `import.meta` because Node refuses to even parse `import.meta` in CJS.
  //   ESM path: __dirname is undefined; we read import.meta.url via indirect
  //     eval so that the *parser* never sees `import.meta` in CJS builds.
  //
  // Note: Node 22+ exposes a global `__dirname` that returns "." outside any
  // module — never trust globalThis.__dirname.
  let here: string;
  const cjsDirname = __dirnameIfCjs();
  if (cjsDirname) {
    here = cjsDirname;
  } else {
    let metaUrl: string | undefined;
    try {
      // Indirect eval keeps `import.meta` out of the CJS parser.
      // eslint-disable-next-line no-eval
      metaUrl = (0, eval)("typeof import.meta !== 'undefined' ? import.meta.url : undefined");
    } catch {
      metaUrl = undefined;
    }
    if (!metaUrl) {
      throw new Error(
        "Cannot locate bundled templates: neither module __dirname nor import.meta.url is available."
      );
    }
    here = path.dirname(url.fileURLToPath(metaUrl));
  }
  const dataPath = path.resolve(here, "..", "..", "data", "templates.json");
  const raw = await fs.readFile(dataPath, "utf-8");
  return JSON.parse(raw) as DisclosureTemplate[];
}

/**
 * Returns the *module* __dirname when running under CJS, or undefined under
 * ESM. We compare against globalThis.__dirname because Node 22+ defines a
 * global __dirname that aliases to process.cwd()-relative ".", which is NOT
 * what we want — we want the compiled module's directory.
 */
function __dirnameIfCjs(): string | undefined {
  try {
    // The module-scope __dirname is shadowed by globalThis.__dirname in ESM
    // (which returns "."), so only trust __dirname when it's an absolute path.
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const candidate = (typeof __dirname !== "undefined" ? __dirname : undefined) as string | undefined;
    if (candidate && candidate !== "." && candidate.startsWith("/")) {
      return candidate;
    }
    return undefined;
  } catch {
    return undefined;
  }
}
