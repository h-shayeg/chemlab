import { afterEach, describe, expect, it, vi } from "vitest";
import { formatDate, formatDateTime, localInputToIso, nowLocalInput, todayIso } from "./format";

describe("format", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("now_local_input_uses_local_time", () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 15, 9, 5));
    expect(nowLocalInput()).toBe("2026-12-15T09:05");
  });

  it("local_input_converts_to_utc_iso", () => {
    expect(localInputToIso("2026-12-15T10:30")).toBe(new Date(2026, 11, 15, 10, 30).toISOString());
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

describe("formatDateTime", () => {
  it("formats_date_time_in_persian_calendar", () => {
    const formatted = formatDateTime("2026-12-15T12:00:00Z");
    expect(formatted).toContain("۱۴۰۵");
    expect(formatted).toContain("آذر");
  });
});
