import { describe, expect, it } from "vitest";
import { buildMetadata, schemaFields } from "./schemaFields";

const SCHEMA = {
  type: "object",
  required: ["scans"],
  properties: {
    scans: { type: "integer", minimum: 1, maximum: 100, title: "تعداد اسکن" },
    resolution_cm1: { type: "number", title: "" },
    mode: { type: "string", enum: ["ATR", "KBr"] },
    solvent: { type: "string" },
    elements: { type: "array", items: { type: "string" } },
  },
};

describe("schemaFields", () => {
  it("reads_kinds_titles_and_limits", () => {
    const fields = schemaFields(SCHEMA);

    expect(fields.map((f) => [f.key, f.kind])).toEqual([
      ["scans", "integer"],
      ["resolution_cm1", "number"],
      ["mode", "enum"],
      ["solvent", "text"],
      ["elements", "list"],
    ]);
    expect(fields[0]).toMatchObject({
      label: "تعداد اسکن",
      minimum: 1,
      maximum: 100,
      required: true,
    });
    expect(fields[1]).toMatchObject({ label: "resolution_cm1", required: false });
    expect(fields[2]?.options).toEqual(["ATR", "KBr"]);
  });

  it("skips_unsupported_shapes", () => {
    const fields = schemaFields({
      properties: {
        extra: { type: "object" },
        counts: { type: "array", items: { type: "number" } },
        ok: { type: "string" },
      },
    });

    expect(fields.map((f) => f.key)).toEqual(["ok"]);
  });

  it("build_metadata_skips_empty_and_converts", () => {
    const result = buildMetadata(schemaFields(SCHEMA), {
      scans: "۱۶",
      resolution_cm1: "",
      mode: "ATR",
      solvent: "  آب  ",
      elements: "Zn، O, ,C",
    });

    expect(result).toEqual({
      scans: 16,
      mode: "ATR",
      solvent: "آب",
      elements: ["Zn", "O", "C"],
    });
  });
});
