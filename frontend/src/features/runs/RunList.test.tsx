import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { fa } from "../../i18n/fa";
import { renderRoute } from "../../test/renderRoute";

vi.mock("../../telegram/useMainButton", () => ({
  useMainButton: vi.fn(),
}));
vi.mock("../../telegram/useBackButton", () => ({
  useBackButton: vi.fn(),
}));
vi.mock("../../telegram/haptics", () => ({
  haptic: {
    tap: vi.fn(),
    success: vi.fn(),
    error: vi.fn(),
  },
}));
vi.mock("../../telegram/sdk", async () => {
  const { createFakeWebApp } = await import("../../test/fakeWebApp");
  return { WebApp: createFakeWebApp() };
});

const SAMPLE = {
  id: "s1",
  project_id: "p1",
  code: "CAT-261215-B1",
  prefix: "CAT",
  material_name: "CuO",
  status: "done",
  synthesis_date: "2026-12-15",
  parent_sample_id: null,
  parent_sample_code: null,
  lineage_root_id: "s1",
  batch_no: 1,
  conditions: {},
  notes: null,
  created_by: "u1",
  created_at: "2026-12-15T12:00:00Z",
  updated_at: "2026-12-15T12:00:00Z",
};

const PROJECT = {
  id: "p1",
  title: "Catalyst Project",
  description: null,
  is_archived: false,
  archived_at: null,
  created_at: "2026-12-15T12:00:00Z",
  updated_at: "2026-12-15T12:00:00Z",
};

const TEST_TYPES = [
  {
    code: "ftir",
    category: "spectroscopy",
    name_en: "FTIR",
    name_fa: "طیف‌سنجی FTIR",
    metadata_schema: {
      type: "object",
      additionalProperties: true,
      properties: {
        scans: { type: "integer", title: "تعداد اسکن" },
      },
    },
    schema_version: 1,
    sort_order: 1,
  },
  {
    code: "xrd",
    category: "structural",
    name_en: "XRD",
    name_fa: "پراش پرتو ایکس XRD",
    metadata_schema: {
      type: "object",
      additionalProperties: true,
      properties: {},
    },
    schema_version: 1,
    sort_order: 2,
  },
];

function makeRun(overrides: Record<string, unknown> = {}) {
  return {
    id: "r1",
    sample_id: "s1",
    test_type_code: "ftir",
    run_at: "2026-12-15T12:00:00Z",
    status: "valid",
    parent_run_id: null,
    lineage_root_id: "r1",
    attempt_no: 1,
    instrument: null,
    operator: null,
    notes: null,
    metadata: {},
    schema_version: 1,
    created_by: "u1",
    created_at: "2026-12-15T12:00:00Z",
    updated_at: "2026-12-15T12:00:00Z",
    ...overrides,
  };
}

function getUrl(input: RequestInfo | URL): URL {
  const raw =
    typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
  return new URL(raw, "http://localhost");
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("RunList", () => {
  it("shows_runs_with_test_type_name", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/samples/s1/runs")) {
        return jsonResponse({ items: [makeRun()], next_cursor: null });
      }
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      if (url.pathname.endsWith("/projects/p1")) return jsonResponse(PROJECT);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/s/s1", { role: "owner" });
    expect(await screen.findByText("طیف‌سنجی FTIR")).toBeInTheDocument();
  });

  it("shows_empty_state_without_runs", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/samples/s1/runs")) {
        return jsonResponse({ items: [], next_cursor: null });
      }
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      if (url.pathname.endsWith("/projects/p1")) return jsonResponse(PROJECT);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/s/s1", { role: "owner" });
    expect(await screen.findByText(fa.runs.empty)).toBeInTheDocument();
  });

  it("shows_attempt_number_for_rerun", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/samples/s1/runs")) {
        return jsonResponse({
          items: [makeRun({ id: "r2", parent_run_id: "r1", attempt_no: 2 })],
          next_cursor: null,
        });
      }
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      if (url.pathname.endsWith("/projects/p1")) return jsonResponse(PROJECT);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/s/s1", { role: "owner" });
    expect(await screen.findByText(/تلاش ۲/)).toBeInTheDocument();
  });

  it("load_more_requests_next_cursor", async () => {
    const cursors: Array<string | null> = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/samples/s1/runs")) {
        const cursor = url.searchParams.get("cursor");
        cursors.push(cursor);
        if (cursor === "next-2") {
          return jsonResponse({
            items: [makeRun({ id: "r2", test_type_code: "xrd" })],
            next_cursor: null,
          });
        }
        return jsonResponse({
          items: [makeRun({ id: "r1", test_type_code: "ftir" })],
          next_cursor: "next-2",
        });
      }
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      if (url.pathname.endsWith("/projects/p1")) return jsonResponse(PROJECT);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/s/s1", { role: "owner" });
    expect(await screen.findByText("طیف‌سنجی FTIR")).toBeInTheDocument();

    fireEvent.click(screen.getByText(fa.common.loadMore));
    expect(await screen.findByText("پراش پرتو ایکس XRD")).toBeInTheDocument();
    expect(cursors).toContain("next-2");
  });

  it("tap_opens_run_page", async () => {
    const run = makeRun({ id: "r1" });
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/samples/s1/runs")) {
        return jsonResponse({ items: [run], next_cursor: null });
      }
      if (url.pathname.endsWith("/runs/r1")) return jsonResponse(run);
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      if (url.pathname.endsWith("/projects/p1")) return jsonResponse(PROJECT);
      return jsonResponse({ detail: "not found" }, 404);
    });

    const { router } = await renderRoute("/s/s1", { role: "owner" });
    fireEvent.click(await screen.findByText("طیف‌سنجی FTIR"));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/r/r1");
    });
  });
});
