import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { SampleOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { WebApp } from "../../telegram/sdk";
import { useMainButton } from "../../telegram/useMainButton";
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

const sampleUrl = (id: string) => `GET /api/v1/w/${TEST_WORKSPACE_ID}/samples/${id}`;
const deleteSampleUrl = (id: string) => `DELETE /api/v1/w/${TEST_WORKSPACE_ID}/samples/${id}`;

function stubSampleWithProject(status: "active" | "archived", { runs = 200 } = {}) {
  return stubFetch({
    [sampleUrl("s1")]: { status: 200, body: makeSample() },
    [`GET /api/v1/w/${TEST_WORKSPACE_ID}/files`]: {
      status: 200,
      body: { items: [], next_cursor: null },
    },
    [`GET /api/v1/w/${TEST_WORKSPACE_ID}/samples/s1/runs`]: {
      status: runs,
      body:
        runs === 200
          ? { items: [], next_cursor: null }
          : { error: { code: "INTERNAL", message: "boom" } },
    },
    [`GET /api/v1/w/${TEST_WORKSPACE_ID}/projects/p1`]: {
      status: 200,
      body: {
        id: "p1",
        title: "پروژه",
        description: null,
        status,
        created_by: "01950000-0000-7000-8000-000000000001",
        created_at: "2026-12-01T00:00:00Z",
        updated_at: "2026-12-01T00:00:00Z",
      },
    },
  });
}

const newRunButtonShown = () =>
  vi.mocked(useMainButton).mock.calls.some(([text]) => text === fa.runs.new);

describe("sample_page", () => {
  beforeEach(() => {
    clearToken();
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    clearToken();
    vi.unstubAllGlobals();
  });

  it("shows_code_material_and_status", async () => {
    stubFetch({
      [sampleUrl("s1")]: {
        status: 200,
        body: makeSample({ code: "ZNO-261215-B1", material_name: "اکسید روی", status: "planned" }),
      },
    });

    await renderRoute("/s/s1");

    expect(await screen.findByText("ZNO-261215-B1")).toBeTruthy();
    expect(screen.getByText("اکسید روی")).toBeTruthy();
    expect(screen.getByText(fa.samples.status.planned)).toBeTruthy();
  });

  it("shows_synthesis_date_in_persian_calendar", async () => {
    stubFetch({
      [sampleUrl("s1")]: {
        status: 200,
        body: makeSample({ synthesis_date: "2026-12-15" }),
      },
    });

    await renderRoute("/s/s1");

    const dateEl = await screen.findByText(/۱۴۰۵/);
    expect(dateEl.textContent).toContain("آذر");
  });

  it("shows_only_filled_conditions", async () => {
    stubFetch({
      [sampleUrl("s1")]: {
        status: 200,
        body: {
          ...makeSample(),
          conditions: { temperature_c: 80, solvent: null },
        },
      },
    });

    await renderRoute("/s/s1");

    expect(await screen.findByText(fa.samples.cond.temperature_c)).toBeTruthy();
    expect(screen.getByText("80")).toBeTruthy();
    expect(screen.queryByText(fa.samples.cond.solvent)).toBeNull();
  });

  it("shows_reagents", async () => {
    stubFetch({
      [sampleUrl("s1")]: {
        status: 200,
        body: {
          ...makeSample(),
          conditions: {
            reagents: [
              { name: "Zn(NO3)2", amount: 2.5, unit: "g" },
              { name: "NaOH", amount: null, unit: null },
            ],
          },
        },
      },
    });

    await renderRoute("/s/s1");

    expect(await screen.findByText(fa.samples.cond.reagents)).toBeTruthy();
    expect(screen.getByText("Zn(NO3)2 2.5 g")).toBeTruthy();
    expect(screen.getByText("NaOH")).toBeTruthy();
  });

  it("hides_conditions_section_when_empty", async () => {
    stubFetch({
      [sampleUrl("s1")]: {
        status: 200,
        body: {
          ...makeSample(),
          conditions: { temperature_c: null, solvent: "", reagents: [] },
        },
      },
    });

    await renderRoute("/s/s1");
    await screen.findByText("ZNO-261215-B1");

    expect(screen.queryByText(fa.samples.conditions)).toBeNull();
  });

  it("repeat_links_to_parent_sample", async () => {
    const parent = makeSample({ id: "s-parent", code: "ZNO-261210-B1" });
    const child = makeSample({
      id: "s-child",
      code: "ZNO-261215-B2",
      parent_sample_id: parent.id,
    });

    stubFetch({
      [sampleUrl(child.id)]: { status: 200, body: child },
      [sampleUrl(parent.id)]: { status: 200, body: parent },
    });

    const { router } = await renderRoute(`/s/${child.id}`);
    const parentLink = await screen.findByText(fa.samples.repeatOf(parent.code));
    fireEvent.click(parentLink);

    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/s/${parent.id}`);
    });
  });

  it("not_found_message_on_404", async () => {
    stubFetch({
      [sampleUrl("missing")]: {
        status: 404,
        body: { error: { code: "NOT_FOUND", message: "Sample not found" } },
      },
    });

    await renderRoute("/s/missing");

    expect(await screen.findByText(fa.samples.notFound)).toBeTruthy();
  });

  it("delete_hidden_for_member", async () => {
    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample() },
    });

    await renderRoute("/s/s1", { role: "member" });
    await screen.findByText("ZNO-261215-B1");

    expect(screen.queryByRole("button", { name: fa.samples.delete })).toBeNull();
  });

  it("delete_confirmed_deletes_and_opens_project", async () => {
    vi.mocked(WebApp.showConfirm).mockImplementation((_msg, cb) => cb?.(true));
    const sample = makeSample({ id: "s1", project_id: "p-42" });
    const stub = stubFetch({
      [sampleUrl("s1")]: { status: 200, body: sample },
      [deleteSampleUrl("s1")]: { status: 204 },
    });

    const { router } = await renderRoute("/s/s1", { role: "admin" });
    fireEvent.click(await screen.findByRole("button", { name: fa.samples.delete }));

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/p/p-42");
    });
    expect(
      stub.calls.some(
        (call) => call.method === "DELETE" && call.url.pathname.endsWith("/samples/s1"),
      ),
    ).toBe(true);
  });

  it("delete_cancelled_sends_nothing", async () => {
    vi.mocked(WebApp.showConfirm).mockImplementation((_msg, cb) => cb?.(false));
    const stub = stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample() },
      [deleteSampleUrl("s1")]: { status: 204 },
    });

    await renderRoute("/s/s1", { role: "owner" });
    fireEvent.click(await screen.findByRole("button", { name: fa.samples.delete }));

    await waitFor(() => {
      expect(WebApp.showConfirm).toHaveBeenCalledWith(
        fa.samples.confirmDelete,
        expect.any(Function),
      );
    });
    expect(stub.calls.some((call) => call.method === "DELETE")).toBe(false);
  });

  it("edit_button_opens_edit_form", async () => {
    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample() },
    });

    const { router } = await renderRoute("/s/s1", { role: "member" });
    fireEvent.click(await screen.findByRole("button", { name: fa.common.edit }));

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s1/edit");
    });
  });

  it("edit_button_hidden_for_viewer", async () => {
    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample() },
    });

    await renderRoute("/s/s1", { role: "viewer" });
    await screen.findByText("ZNO-261215-B1");

    expect(screen.queryByRole("button", { name: fa.common.edit })).toBeNull();
  });

  it("repeat_button_opens_repeat_form", async () => {
    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample() },
    });

    const { router } = await renderRoute("/s/s1", { role: "member" });
    fireEvent.click(await screen.findByRole("button", { name: fa.samples.repeat.button }));

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s1/repeat");
    });
  });

  it("repeat_button_hidden_for_viewer", async () => {
    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample() },
    });

    await renderRoute("/s/s1", { role: "viewer" });
    await screen.findByText("ZNO-261215-B1");

    expect(screen.queryByRole("button", { name: fa.samples.repeat.button })).toBeNull();
  });

  it("main_button_new_run_on_active_project", async () => {
    stubSampleWithProject("active");

    const { router } = await renderRoute("/s/s1", { role: "member" });
    await waitFor(() => {
      expect(newRunButtonShown()).toBe(true);
    });

    const onClick = vi.mocked(useMainButton).mock.calls.at(-1)?.[1];
    await act(async () => {
      onClick?.();
    });
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s1/new-run");
    });
  });

  it("no_new_run_button_on_archived_project", async () => {
    const stub = stubSampleWithProject("archived");

    await renderRoute("/s/s1");
    await waitFor(() => {
      expect(stub.calls.some((call) => call.url.pathname.endsWith("/projects/p1"))).toBe(true);
    });
    await act(async () => {});

    expect(newRunButtonShown()).toBe(false);
  });

  it("no_new_run_button_for_viewer", async () => {
    stubSampleWithProject("active");

    await renderRoute("/s/s1", { role: "viewer" });
    await screen.findByText("ZNO-261215-B1");
    await act(async () => {});

    expect(newRunButtonShown()).toBe(false);
  });

  it("no_new_run_button_when_run_list_fails", async () => {
    stubSampleWithProject("active", { runs: 500 });

    await renderRoute("/s/s1");
    expect(await screen.findByText(fa.common.actionFailed)).toBeTruthy();
    await act(async () => {});

    // The last registration wins the button text, so it must be the retry one.
    expect(vi.mocked(useMainButton).mock.calls.at(-1)?.[0]).toBe(fa.common.retry);
  });
});
