import { describe, expect, it } from "vitest";
import { fa } from "../../i18n/fa";
import { metadataRows } from "./metadata";

describe("metadataRows", () => {
  it("keeps_schema_order_then_extra_keys", () => {
    const schema = {
      type: "object",
      properties: {
        mode: { type: "string", title: "حالت" },
        scans: { type: "integer", title: "تعداد اسکن" },
        unused: { type: "string", title: "استفاده‌نشده" },
      },
    };
    const metadata = {
      extra_key: "custom",
      scans: 32,
      mode: "ATR",
    };

    expect(metadataRows(schema, metadata)).toEqual([
      { key: "mode", label: "حالت", value: "ATR" },
      { key: "scans", label: "تعداد اسکن", value: "32" },
      { key: "extra_key", label: "extra_key", value: "custom" },
    ]);
  });

  it("skips_empty_values", () => {
    const schema = {
      type: "object",
      properties: {
        empty_str: { type: "string", title: "رشته خالی" },
        null_val: { type: "string", title: "خالی" },
        empty_arr: { type: "array", title: "آرایه خالی" },
        zero_val: { type: "number", title: "صفر" },
        bool_false: { type: "boolean", title: "خیر" },
        bool_true: { type: "boolean", title: "بله" },
        nested: { type: "object", title: "شیء" },
      },
    };
    const metadata = {
      empty_str: "",
      null_val: null,
      empty_arr: [],
      zero_val: 0,
      bool_false: false,
      bool_true: true,
      nested: { a: 1 },
    };

    expect(metadataRows(schema, metadata)).toEqual([
      { key: "zero_val", label: "صفر", value: "0" },
      { key: "bool_false", label: "خیر", value: fa.common.no },
      { key: "bool_true", label: "بله", value: fa.common.yes },
      { key: "nested", label: "شیء", value: '{"a":1}' },
    ]);
  });

  it("joins_array_values", () => {
    const schema = {
      type: "object",
      properties: {
        elements: { type: "array", title: "عنصرها" },
      },
    };

    expect(metadataRows(schema, { elements: ["Cu", "O", "C"] })).toEqual([
      { key: "elements", label: "عنصرها", value: "Cu، O، C" },
    ]);
  });
});
