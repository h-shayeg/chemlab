import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { ProjectOut, SampleOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";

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

function makeProject(overrides: Partial<ProjectOut> = {}): ProjectOut {
  return {
    id: "p1",
    title: "کاتالیست روی",
    description: null,
    status: "active",
    created_by: "01950000-0000-7000-8000-000000000001",
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    ...overrides,
  };
}

function makeSample(overrides: Partial<SampleOut> = {}): SampleOut {
  return {
    id: "s1",
    project_id: "p1",
    code: "ZNO-261215-B1",
    code_prefix: "ZNO",
    batch_no: 1,
    material_name: "اکسید روی",
    synthesis_date: "2026-12-15",
    conditions: {},
    notes: null,
    status: "done",
    parent_sample_id: null,
    qr_token: "qr-1",
    metadata: {},
    created_by: "01950000-0000-7000-8000-000000000001",
    created_at: "2026-12-15T00:00:00Z",
    updated_at: "2026-12-15T00:00:00Z",
    ...overrides,
  };
}

const PROJECT_URL = `GET /api/v1/w/${TEST_WORKSPACE_ID}/projects/p1`;
const SAMPLES_URL = `GET /api/v1/w/${TEST_WORKSPACE_ID}/projects/p1/samples`;

describe("sample_list", () => {
  beforeEach(() => {
    clearToken();
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    clearToken();
    vi.unstubAllGlobals();
  });

  it("shows_samples_of_project", async () => {
    stubFetch({
      [PROJECT_URL]: { status: 200, body: makeProject() },
      [SAMPLES_URL]: {
        status: 200,
        body: {
          items: [
            makeSample({
              id: "s1",
              code: "ZNO-261215-B1",
              material_name: "اکسید روی",
              status: "done",
            }),
          ],
          next_cursor: null,
        },
      },
    });

    await renderRoute("/p/p1");

    const codeEl = await screen.findByText("ZNO-261215-B1");
    const row = codeEl.closest("button");
    expect(row).toBeTruthy();
    if (row) {
      expect(within(row).getByText(/اکسید روی/)).toBeTruthy();
      expect(within(row).getByText(fa.samples.status.done)).toBeTruthy();
    }
  });

  it("shows_empty_state_without_samples", async () => {
    stubFetch({
      [PROJECT_URL]: { status: 200, body: makeProject() },
      [SAMPLES_URL]: {
        status: 200,
        body: { items: [], next_cursor: null },
      },
    });

    await renderRoute("/p/p1");

    expect(await screen.findByText(fa.samples.empty)).toBeTruthy();
  });

  it("first_request_sends_no_status", async () => {
    const stub = stubFetch({
      [PROJECT_URL]: { status: 200, body: makeProject() },
      [SAMPLES_URL]: {
        status: 200,
        body: { items: [makeSample()], next_cursor: null },
      },
    });

    await renderRoute("/p/p1");
    await screen.findByText("ZNO-261215-B1");

    const sampleCall = stub.calls.find((call) =>
      call.url.pathname.endsWith("/projects/p1/samples"),
    );
    expect(sampleCall).toBeDefined();
    expect(sampleCall?.url.searchParams.has("status")).toBe(false);
  });

  it("status_chip_requests_that_status", async () => {
    const stub = stubFetch({
      [PROJECT_URL]: { status: 200, body: makeProject() },
      [SAMPLES_URL]: (req) => {
        if (req.url.searchParams.get("status") === "failed") {
          return {
            status: 200,
            body: {
              items: [makeSample({ id: "s-fail", code: "ZNO-261215-B2", status: "failed" })],
              next_cursor: null,
            },
          };
        }
        return {
          status: 200,
          body: { items: [makeSample()], next_cursor: null },
        };
      },
    });

    await renderRoute("/p/p1");
    await screen.findByText("ZNO-261215-B1");

    fireEvent.click(screen.getByRole("button", { name: fa.samples.status.failed }));

    expect(await screen.findByText("ZNO-261215-B2")).toBeTruthy();
    expect(
      stub.calls.some(
        (call) =>
          call.url.pathname.endsWith("/projects/p1/samples") &&
          call.url.searchParams.get("status") === "failed",
      ),
    ).toBe(true);
  });

  it("load_more_requests_next_cursor", async () => {
    const stub = stubFetch({
      [PROJECT_URL]: { status: 200, body: makeProject() },
      [SAMPLES_URL]: (req) => {
        if (req.url.searchParams.get("cursor") === "cur-2") {
          return {
            status: 200,
            body: {
              items: [makeSample({ id: "s2", code: "ZNO-261215-B2" })],
              next_cursor: null,
            },
          };
        }
        return {
          status: 200,
          body: {
            items: [makeSample({ id: "s1", code: "ZNO-261215-B1" })],
            next_cursor: "cur-2",
          },
        };
      },
    });

    await renderRoute("/p/p1");
    await screen.findByText("ZNO-261215-B1");

    fireEvent.click(screen.getByRole("button", { name: fa.common.loadMore }));

    expect(await screen.findByText("ZNO-261215-B2")).toBeTruthy();
    expect(
      stub.calls.some(
        (call) =>
          call.url.pathname.endsWith("/projects/p1/samples") &&
          call.url.searchParams.get("cursor") === "cur-2",
      ),
    ).toBe(true);
  });

  it("tap_opens_sample_page", async () => {
    const sample = makeSample({ id: "s-open", code: "ZNO-261215-B9" });
    stubFetch({
      [PROJECT_URL]: { status: 200, body: makeProject() },
      [SAMPLES_URL]: {
        status: 200,
        body: { items: [sample], next_cursor: null },
      },
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/samples/${sample.id}`]: {
        status: 200,
        body: sample,
      },
    });

    const { router } = await renderRoute("/p/p1");
    fireEvent.click(await screen.findByText("ZNO-261215-B9"));

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s-open");
    });
  });
});
