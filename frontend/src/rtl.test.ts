import { describe, expect, it } from "vitest";

const PHYSICAL_DIR_RE = /\b(ml|mr|pl|pr|left|right)-|\btext-(left|right)\b/;

describe("rtl", () => {
  it("no_physical_direction_classes", () => {
    const files = import.meta.glob<string>("./**/*.tsx", {
      query: "?raw",
      import: "default",
      eager: true,
    });
    const entries = Object.entries(files);
    expect(entries.length).toBeGreaterThan(0);

    for (const [path, source] of entries) {
      expect(source, `Physical direction class found in ${path}`).not.toMatch(PHYSICAL_DIR_RE);
    }
  });
});
