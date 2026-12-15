import { afterEach, describe, expect, it, vi } from "vitest";
import { formatDate, todayIso } from "./format";

describe("format", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("formats_date_in_persian_calendar", () => {
    const formatted = formatDate("2026-12-15");
    expect(formatted).toContain("۱۴۰۵");
    expect(formatted).toContain("آذر");
  });

  it("today_iso_uses_local_date", () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 15, 0, 30));
    expect(todayIso()).toBe("2026-12-15");
  });
});
