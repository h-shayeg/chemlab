import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { FileOut, Spectrum } from "../../api/types";
import { fa } from "../../i18n/fa";
import { type RouteHandler, stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";
import { isDrawable } from "./api";
import { formatValue } from "./SpectrumChart";
import { pinchRange } from "./zoom";

const charts = vi.hoisted(() => [] as { options: unknown; data: unknown }[]);

// jsdom has no canvas: only what the chart is given can be checked here.
vi.mock("uplot", () => ({
  default: class {
    over = document.createElement("div");
    scales = {};
    width = 320;
    constructor(options: unknown, data: unknown) {
      charts.push({ options, data });
    }
    destroy() {}
    redraw() {}
    setSize() {}
    setScale() {}
    setCursor() {}
    posToVal() {
      return 0;
    }
  },
}));
vi.mock("../../telegram/useMainButton", () => ({ useMainButton: vi.fn() }));
vi.mock("../../telegram/useBackButton", () => ({ useBackButton: vi.fn() }));
vi.mock("../../telegram/haptics", () => ({
  haptic: { tap: vi.fn(), success: vi.fn(), error: vi.fn() },
}));
vi.mock("../../telegram/sdk", async () => {
  const { createFakeWebApp } = await import("../../test/fakeWebApp");
  return { WebApp: createFakeWebApp(), getInitData: () => "" };
});

const base = `/api/v1/w/${TEST_WORKSPACE_ID}`;
const file: FileOut = {
  id: "f1",
  sample_id: "s1",
  test_run_id: "r1",
  kind: "raw",
  source: "upload",
  original_name: "peaks.XY",
  thumbnail_url: null,
  caption: null,
  mime_type: "text/plain",
  size_bytes: 2048,
  status: "ready",
  uploaded_by: "someone-else",
  created_at: "2026-12-01T00:00:00Z",
  confirmed_at: "2026-12-01T00:00:00Z",
};
const spectrum: Spectrum = {
  x: [400, 1000, 4000],
  y: [1, 3, 2],
  x_label: "Wavenumber (cm⁻¹)",
  y_label: null,
  x_reversed: true,
  points_total: 5000,
  scans: 2,
};
const previewRoute = `GET ${base}/files/f1/preview`;

function stub(items: FileOut[], preview?: RouteHandler, testType = "FTIR") {
  return stubFetch({
    [`GET ${base}/runs/r1`]: {
      status: 200,
      body: {
        id: "r1",
        sample_id: "s1",
        test_type_code: testType,
        attempt_no: 1,
        parent_run_id: null,
        status: "valid",
        run_at: "2026-12-01T08:00:00Z",
        instrument: null,
        operator: null,
        metadata: {},
        notes: null,
      },
    },
    [`GET ${base}/runs/r1/lineage`]: { status: 200, body: [] },
    [`GET ${base}/files`]: { status: 200, body: { items, next_cursor: null } },
    ...(preview ? { [previewRoute]: preview } : {}),
  });
}

const ready = { status: 200, body: { status: "ready", error: null, data: spectrum } };

async function openChart() {
  await renderRoute("/r/r1");
  fireEvent.click(await screen.findByRole("button", { name: fa.preview.show }));
}

describe("run_chart", () => {
  beforeEach(() => {
    charts.length = 0;
  });

  afterEach(() => {
    clearToken();
    vi.unstubAllGlobals();
  });

  it("draws_the_curve_only_when_asked_and_right_to_left_for_infrared", async () => {
    const { calls } = stub([file], ready);
    await renderRoute("/r/r1");
    const show = await screen.findByRole("button", { name: fa.preview.show });
    expect(calls.some((call) => call.url.pathname.endsWith("/preview"))).toBe(false);

    fireEvent.click(show);
    await screen.findByRole("img", { name: fa.preview.label("peaks.XY") });
    expect(charts).toHaveLength(1);
    expect(charts[0]?.data).toEqual([spectrum.x, spectrum.y]);
    expect(charts[0]?.options).toMatchObject({ scales: { x: { dir: -1, time: false } } });
    expect(screen.getByText(fa.preview.firstScan)).toBeTruthy();
    expect(screen.getByText(fa.preview.reduced(5000))).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: fa.preview.hide }));
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("asks_again_while_the_chart_is_being_built", async () => {
    let asked = 0;
    stub([file], () => {
      asked += 1;
      return asked === 1
        ? { status: 200, body: { status: "pending", error: null, data: null } }
        : ready;
    });
    await openChart();
    expect(await screen.findByText(fa.preview.making)).toBeTruthy();
    await waitFor(() => expect(charts).toHaveLength(1), { timeout: 5000 });
    expect(asked).toBe(2);
  }, 10_000);

  it("says_why_a_file_cannot_be_drawn", async () => {
    stub([file], { status: 200, body: { status: "failed", error: "binary", data: null } });
    await openChart();
    expect(await screen.findByText(fa.preview.failure.binary)).toBeTruthy();
    expect(charts).toHaveLength(0);
  });

  it("offers_a_retry_when_the_request_fails", async () => {
    stub([file], { status: 400, body: { error: { code: "BAD", message: "no" } } });
    await openChart();
    expect(await screen.findByRole("button", { name: fa.common.retry })).toBeTruthy();
  });

  it("offers_no_chart_for_other_files_or_test_types", async () => {
    stub([{ ...file, original_name: "photo.png" }]);
    await renderRoute("/r/r1");
    await screen.findByText("photo.png");
    expect(screen.queryByRole("button", { name: fa.preview.show })).toBeNull();
  });
});

describe("drawable_files", () => {
  it("goes_by_test_type_and_ending", () => {
    expect(isDrawable("XRD", "a.b.XRDML")).toBe(true);
    expect(isDrawable("FTIR", "a.jdx")).toBe(true);
    expect(isDrawable("FTIR", "a.xrdml")).toBe(false);
    expect(isDrawable("SEM", "a.csv")).toBe(false);
    expect(isDrawable("XRD", "csv")).toBe(false);
  });
});

describe("pinch_range", () => {
  const data = [0, 100] as const;

  it("keeps_the_values_under_the_fingers", () => {
    expect(pinchRange([40, 60], [0.25, 0.75], data)).toEqual([30, 70]);
  });

  it("stays_inside_the_data", () => {
    expect(pinchRange([10, 90], [0.4, 0.6], data)).toEqual([0, 100]);
    expect(pinchRange([0, 10], [0.5, 0.75], data)).toEqual([0, 40]);
  });

  it("ignores_fingers_that_meet_or_cross", () => {
    expect(pinchRange([40, 60], [0.5, 0.52], data)).toBeNull();
    expect(pinchRange([40, 60], [0.75, 0.25], data)).toBeNull();
  });
});

describe("format_value", () => {
  it("keeps_small_numbers_exact_and_shortens_large_ones", () => {
    expect(formatValue(1.005)).toBe("1.005");
    expect(formatValue(0.00234)).toBe("0.00234");
    expect(formatValue(125_000)).toBe("125K");
  });
});
