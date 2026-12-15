import { describe, expect, it } from "vitest";
import { parseNumber } from "./numbers";

describe("numbers", () => {
  it("parses_persian_digits_and_decimal_separator", () => {
    expect(parseNumber("۷٫۵")).toBe(7.5);
  });

  it("empty_text_is_null", () => {
    expect(parseNumber("")).toBeNull();
    expect(parseNumber("   ")).toBeNull();
  });

  it("bad_text_is_nan", () => {
    expect(Number.isNaN(parseNumber("abc"))).toBe(true);
  });
});
