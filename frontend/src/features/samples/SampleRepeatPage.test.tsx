import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { SampleOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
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
    code: "ZNO-261210-B1",
    code_prefix: "ZNO",
    batch_no: 1,
    material_name: "اکسید روی",
    synthesis_date: "2026-12-10",
    conditions: { temperature_c: 80 },
    notes: null,
    status: "done",
    parent_sample_id: null,
    qr_token: "qr-1",
    metadata: {},
    created_by: "01950000-0000-7000-8000-000000000001",
    created_at: "2026-12-10T00:00:00Z",
    updated_at: "2026-12-10T00:00:00Z",
    ...overrides,
  };
}

const sampleUrl = (id: string) => `GET /api/v1/w/${TEST_WORKSPACE_ID}/samples/${id}`;
const repeatUrl = (id: string) => `POST /api/v1/w/${TEST_WORKSPACE_ID}/samples/${id}/repeat`;

async function clickMainButton() {
  await waitFor(() => {
    const lastCall = vi.mocked(useMainButton).mock.calls.at(-1);
    expect(lastCall?.[2]?.enabled).toBe(true);
  });
  const onClick = vi.mocked(useMainButton).mock.calls.at(-1)?.[1];
  expect(onClick).toBeDefined();
  await act(async () => {
    onClick?.();
  });
}

describe("sample_repeat_page", () => {
  beforeEach(() => {
    clearToken();
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
    cleanup();
    clearToken();
    vi.unstubAllGlobals();
  });

  it("repeat_posts_and_opens_new_sample", async () => {
    const parent = makeSample();
    const created = makeSample({
      id: "s2",
      code: "ZNO-261215-B2",
      batch_no: 2,
      synthesis_date: "2026-12-15",
      parent_sample_id: "s1",
    });

    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: parent },
      [repeatUrl("s1")]: { status: 201, body: created },
    });

    const { router } = await renderRoute("/s/s1/repeat");
    await screen.findByLabelText(fa.samples.synthesisDate);

    await clickMainButton();

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s2");
    });
    expect(haptic.success).toHaveBeenCalledTimes(1);
  });

  it("date_defaults_to_local_today", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 15, 0, 30));

    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample() },
    });

    await renderRoute("/s/s1/repeat");

    expect(await screen.findByLabelText(fa.samples.synthesisDate)).toHaveValue("2026-12-15");
  });

  it("material_defaults_to_parent", async () => {
    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample({ material_name: "اکسید روی" }) },
    });

    await renderRoute("/s/s1/repeat");

    expect(await screen.findByLabelText(fa.samples.material)).toHaveValue("اکسید روی");
  });

  it("unchanged_material_is_not_sent", async () => {
    const stub = stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample({ material_name: "اکسید روی" }) },
      [repeatUrl("s1")]: {
        status: 201,
        body: makeSample({ id: "s2", code: "ZNO-261215-B2", parent_sample_id: "s1" }),
      },
    });

    await renderRoute("/s/s1/repeat");
    await screen.findByLabelText(fa.samples.material);

    await clickMainButton();

    await waitFor(() => {
      expect(stub.calls.some((call) => call.method === "POST")).toBe(true);
    });
    const postCall = stub.calls.find((call) => call.method === "POST");
    expect(postCall?.body).not.toHaveProperty("material_name");
    expect(postCall?.body).toMatchObject({ status: "done", notes: null });
  });

  it("changed_material_is_sent", async () => {
    const stub = stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample({ material_name: "اکسید روی" }) },
      [repeatUrl("s1")]: {
        status: 201,
        body: makeSample({
          id: "s2",
          code: "ZNO-261215-B2",
          material_name: "اکسید مس",
          parent_sample_id: "s1",
        }),
      },
    });

    await renderRoute("/s/s1/repeat");
    const materialInput = await screen.findByLabelText(fa.samples.material);
    fireEvent.change(materialInput, { target: { value: "  اکسید مس  " } });

    await clickMainButton();

    await waitFor(() => {
      expect(stub.calls.some((call) => call.method === "POST")).toBe(true);
    });
    const postCall = stub.calls.find((call) => call.method === "POST");
    expect(postCall?.body).toMatchObject({ material_name: "اکسید مس" });
  });

  it("archived_project_shows_message", async () => {
    stubFetch({
      [sampleUrl("s1")]: { status: 200, body: makeSample() },
      [repeatUrl("s1")]: {
        status: 409,
        body: { error: { code: "CONFLICT", message: "Project is archived" } },
      },
    });

    await renderRoute("/s/s1/repeat");
    await screen.findByLabelText(fa.samples.material);

    await clickMainButton();

    expect(await screen.findByText(fa.samples.repeat.projectArchived)).toBeTruthy();
    expect(haptic.error).toHaveBeenCalledTimes(1);
  });

  it("new_sample_page_needs_no_second_request", async () => {
    const parent = makeSample();
    const created = makeSample({
      id: "s2",
      code: "ZNO-261215-B2",
      batch_no: 2,
      synthesis_date: "2026-12-15",
      parent_sample_id: "s1",
    });

    const stub = stubFetch({
      [sampleUrl("s1")]: { status: 200, body: parent },
      [repeatUrl("s1")]: { status: 201, body: created },
    });

    await renderRoute("/s/s1/repeat");
    await screen.findByLabelText(fa.samples.material);

    await clickMainButton();

    expect(await screen.findByText("ZNO-261215-B2")).toBeTruthy();
    expect(
      stub.calls.some((call) => call.method === "GET" && call.url.pathname.endsWith("/samples/s2")),
    ).toBe(false);
  });
});
