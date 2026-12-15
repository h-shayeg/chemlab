import { describe, expect, it } from "vitest";
import { formatDate } from "./format";

describe("format", () => {
  it("formats_date_in_persian_calendar", () => {
    const formatted = formatDate("2026-12-15");
    expect(formatted).toContain("۱۴۰۵");
    expect(formatted).toContain("آذر");
  });
});
