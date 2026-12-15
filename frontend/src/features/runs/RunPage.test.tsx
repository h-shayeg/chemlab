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
        mode: { type: "string", title: "حالت" },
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
    instrument: "Bruker Alpha",
    operator: "علی",
    notes: "یادداشت آزمون",
    metadata: { scans: 32 },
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

describe("RunPage", () => {
  it("shows_test_type_status_and_time", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/runs/r1")) return jsonResponse(makeRun());
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/r/r1", { role: "owner" });
    expect(await screen.findByText("طیف‌سنجی FTIR")).toBeInTheDocument();
    expect(screen.getByText("ftir")).toBeInTheDocument();
    expect(screen.getByText(fa.runs.status.valid)).toBeInTheDocument();
    expect(screen.getByText(/۱۴۰۵/)).toBeInTheDocument();
  });

  it("shows_metadata_with_schema_titles", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/runs/r1")) {
        return jsonResponse(makeRun({ metadata: { scans: 32, mode: "ATR" } }));
      }
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/r/r1", { role: "owner" });
    expect(await screen.findByText("تعداد اسکن")).toBeInTheDocument();
    expect(screen.getByText("32")).toBeInTheDocument();
    expect(screen.getByText("حالت")).toBeInTheDocument();
    expect(screen.getByText("ATR")).toBeInTheDocument();
  });

  it("shows_metadata_keys_missing_from_schema", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/runs/r1")) {
        return jsonResponse(makeRun({ metadata: { custom_param: "val-9" } }));
      }
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/r/r1", { role: "owner" });
    expect(await screen.findByText("custom_param")).toBeInTheDocument();
    expect(screen.getByText("val-9")).toBeInTheDocument();
  });

  it("hides_metadata_section_when_empty", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/runs/r1")) {
        return jsonResponse(makeRun({ metadata: {} }));
      }
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/r/r1", { role: "owner" });
    expect(await screen.findByText("طیف‌سنجی FTIR")).toBeInTheDocument();
    expect(screen.queryByText(fa.runs.metadata)).not.toBeInTheDocument();
  });

  it("links_to_sample", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/runs/r1")) return jsonResponse(makeRun());
      if (url.pathname.endsWith("/samples/s1/runs")) {
        return jsonResponse({ items: [makeRun()], next_cursor: null });
      }
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      if (url.pathname.endsWith("/projects/p1")) return jsonResponse(PROJECT);
      return jsonResponse({ detail: "not found" }, 404);
    });

    const { router } = await renderRoute("/r/r1", { role: "owner" });
    fireEvent.click(await screen.findByText(fa.runs.sample("CAT-261215-B1")));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s1");
    });
  });

  it("links_to_parent_run", async () => {
    const r1 = makeRun({ id: "r1", attempt_no: 1 });
    const r2 = makeRun({ id: "r2", parent_run_id: "r1", attempt_no: 2 });
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/runs/r2")) return jsonResponse(r2);
      if (url.pathname.endsWith("/runs/r1")) return jsonResponse(r1);
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      return jsonResponse({ detail: "not found" }, 404);
    });

    const { router } = await renderRoute("/r/r2", { role: "owner" });
    fireEvent.click(await screen.findByText(fa.runs.repeatOf));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/r/r1");
    });
  });

  it("not_found_message_on_404", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) return jsonResponse(TEST_TYPES);
      if (url.pathname.endsWith("/runs/r1")) return jsonResponse({ detail: "Not found" }, 404);
      return jsonResponse({ detail: "not found" }, 404);
    });

    await renderRoute("/r/r1", { role: "owner" });
    expect(await screen.findByText(fa.runs.notFound)).toBeInTheDocument();
  });

  it("test_types_are_requested_once", async () => {
    let testTypeRequests = 0;
    const r1 = makeRun({ id: "r1", test_type_code: "ftir" });
    const r2 = makeRun({ id: "r2", test_type_code: "xrd" });
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = getUrl(input);
      if (url.pathname.endsWith("/test-types")) {
        testTypeRequests += 1;
        return jsonResponse(TEST_TYPES);
      }
      if (url.pathname.endsWith("/runs/r1")) return jsonResponse(r1);
      if (url.pathname.endsWith("/runs/r2")) return jsonResponse(r2);
      if (url.pathname.endsWith("/samples/s1")) return jsonResponse(SAMPLE);
      return jsonResponse({ detail: "not found" }, 404);
    });

    const { router } = await renderRoute("/r/r1", { role: "owner" });
    expect(await screen.findByText("طیف‌سنجی FTIR")).toBeInTheDocument();

    await router.navigate("/r/r2");
    expect(await screen.findByText("پراش پرتو ایکس XRD")).toBeInTheDocument();
    expect(testTypeRequests).toBe(1);
  });
});
