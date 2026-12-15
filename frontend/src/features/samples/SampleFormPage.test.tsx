import type { InfiniteData } from "@tanstack/react-query";
import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { PageSampleOut, SampleOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";
import { sampleKeys } from "./api";

const mainButtonCalls = vi.hoisted(
  () =>
    [] as Array<{
      text: string;
      onClick: () => void;
      options?: { enabled?: boolean; loading?: boolean };
    }>,
);

vi.mock("../../telegram/useMainButton", () => ({
  useMainButton: vi.fn(
    (text: string, onClick: () => void, options?: { enabled?: boolean; loading?: boolean }) => {
      mainButtonCalls.push({ text, onClick, options });
    },
  ),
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

function latestMainButton() {
  return mainButtonCalls[mainButtonCalls.length - 1];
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

const SAMPLES_PATH = `/api/v1/w/${TEST_WORKSPACE_ID}/samples`;

describe("sample_form", () => {
  beforeEach(() => {
    clearToken();
    mainButtonCalls.length = 0;
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    clearToken();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("create_posts_sample_and_opens_it", async () => {
    const created = makeSample({ id: "s-new", project_id: "p1", code: "ZNO-261215-B1" });
    const stub = stubFetch({
      [`POST ${SAMPLES_PATH}`]: { status: 201, body: created },
    });

    const { router } = await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.form.prefix), {
      target: { value: "ZNO" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.material), {
      target: { value: "اکسید روی" },
    });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s-new");
    });
    const postCall = stub.calls.find((call) => call.method === "POST");
    expect(postCall?.body).toMatchObject({
      project_id: "p1",
      code_prefix: "ZNO",
      material_name: "اکسید روی",
    });
    expect(await screen.findByText("ZNO-261215-B1")).toBeTruthy();
  });

  it("prefix_is_sent_in_upper_case", async () => {
    const created = makeSample({ id: "s-upper", code_prefix: "ZNO" });
    const stub = stubFetch({
      [`POST ${SAMPLES_PATH}`]: { status: 201, body: created },
    });

    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.form.prefix), {
      target: { value: "zno" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.material), {
      target: { value: "اکسید روی" },
    });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      const postCall = stub.calls.find((call) => call.method === "POST");
      expect(postCall?.body).toMatchObject({ code_prefix: "ZNO" });
    });
  });

  it("date_defaults_to_local_today", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 15, 0, 30));

    await renderRoute("/p/p1/new-sample");

    const dateInput = screen.getByLabelText(fa.samples.synthesisDate) as HTMLInputElement;
    expect(dateInput.value).toBe("2026-12-15");
  });

  it("prefix_defaults_to_newest_sample_of_project", async () => {
    const { queryClient, router } = await renderRoute("/p/p1/new-sample");
    queryClient.setQueryData<InfiniteData<PageSampleOut>>(
      sampleKeys.list(TEST_WORKSPACE_ID, "p2", null),
      {
        pages: [
          {
            items: [makeSample({ project_id: "p2", code_prefix: "TIO2" })],
            next_cursor: null,
          },
        ],
        pageParams: [undefined],
      },
    );

    await act(async () => {
      await router.navigate("/p/p2/new-sample");
    });

    const prefixInput = screen.getByLabelText(fa.samples.form.prefix) as HTMLInputElement;
    expect(prefixInput.value).toBe("TIO2");
  });

  it("invalid_prefix_disables_main_button", async () => {
    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.material), {
      target: { value: "اکسید روی" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.form.prefix), {
      target: { value: "1AB" },
    });

    expect(await screen.findByText(fa.samples.form.prefixInvalid)).toBeTruthy();
    expect(latestMainButton()?.options?.enabled).toBe(false);
  });

  it("persian_digits_are_sent_as_numbers", async () => {
    const created = makeSample({ id: "s-num" });
    const stub = stubFetch({
      [`POST ${SAMPLES_PATH}`]: { status: 201, body: created },
    });

    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.form.prefix), {
      target: { value: "ZNO" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.material), {
      target: { value: "اکسید روی" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.cond.temperature_c), {
      target: { value: "۸۰" },
    });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      const postCall = stub.calls.find((call) => call.method === "POST");
      expect(postCall?.body).toMatchObject({ conditions: { temperature_c: 80 } });
    });
  });

  it("invalid_number_shows_error", async () => {
    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.cond.temperature_c), {
      target: { value: "گرم" },
    });

    expect(await screen.findByText(fa.samples.form.invalidNumber)).toBeTruthy();
  });

  it("ph_above_14_shows_error", async () => {
    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.cond.ph), {
      target: { value: "15" },
    });

    expect(await screen.findByText(fa.samples.form.phRange)).toBeTruthy();
  });

  it("empty_conditions_are_not_sent", async () => {
    const created = makeSample({ id: "s-empty" });
    const stub = stubFetch({
      [`POST ${SAMPLES_PATH}`]: { status: 201, body: created },
    });

    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.form.prefix), {
      target: { value: "ZNO" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.material), {
      target: { value: "اکسید روی" },
    });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      const postCall = stub.calls.find((call) => call.method === "POST");
      expect(postCall?.body).toMatchObject({ conditions: {} });
    });
  });

  it("reagent_rows_are_sent", async () => {
    const created = makeSample({ id: "s-reag" });
    const stub = stubFetch({
      [`POST ${SAMPLES_PATH}`]: { status: 201, body: created },
    });

    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.form.prefix), {
      target: { value: "ZNO" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.material), {
      target: { value: "اکسید روی" },
    });

    fireEvent.click(screen.getByRole("button", { name: fa.samples.form.addReagent }));
    fireEvent.change(screen.getByLabelText(fa.samples.form.reagentName), {
      target: { value: "ZnCl2" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.form.reagentAmount), {
      target: { value: "2.5" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.form.reagentUnit), {
      target: { value: "g" },
    });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      const postCall = stub.calls.find((call) => call.method === "POST");
      expect(postCall?.body).toMatchObject({
        conditions: {
          reagents: [{ name: "ZnCl2", amount: 2.5, unit: "g" }],
        },
      });
    });
  });

  it("reagent_without_name_shows_error", async () => {
    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.form.prefix), {
      target: { value: "ZNO" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.material), {
      target: { value: "اکسید روی" },
    });

    fireEvent.click(screen.getByRole("button", { name: fa.samples.form.addReagent }));
    fireEvent.change(screen.getByLabelText(fa.samples.form.reagentAmount), {
      target: { value: "2.5" },
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    expect(await screen.findByText(fa.samples.form.reagentNameRequired)).toBeTruthy();
  });

  it("server_422_shows_message_under_material", async () => {
    stubFetch({
      [`POST ${SAMPLES_PATH}`]: {
        status: 422,
        body: {
          error: {
            code: "VALIDATION_ERROR",
            message: "Invalid input",
            details: [{ loc: ["body", "material_name"], msg: "نام ماده نامعتبر است" }],
          },
        },
      },
    });

    await renderRoute("/p/p1/new-sample");
    fireEvent.change(screen.getByLabelText(fa.samples.form.prefix), {
      target: { value: "ZNO" },
    });
    fireEvent.change(screen.getByLabelText(fa.samples.material), {
      target: { value: "اکسید روی" },
    });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    expect(await screen.findByText("نام ماده نامعتبر است")).toBeTruthy();
    expect(screen.queryByText(fa.common.saveFailed)).toBeNull();
  });

  it("edit_prefills_fields_from_sample", async () => {
    const sample = makeSample({
      material_name: "دی‌اکسید تیتانیوم",
      status: "planned",
      notes: "یادداشت اولیه",
      conditions: {
        temperature_c: 80,
        solvent: "اتانول",
        reagents: [{ name: "ZnCl2", amount: 2.5, unit: "g" }],
      },
    });
    stubFetch({
      [`GET ${SAMPLES_PATH}/s1`]: { status: 200, body: sample },
    });

    await renderRoute("/s/s1/edit");

    const materialInput = (await screen.findByLabelText(fa.samples.material)) as HTMLInputElement;
    expect(materialInput.value).toBe("دی‌اکسید تیتانیوم");
    expect((screen.getByLabelText(fa.samples.cond.temperature_c) as HTMLInputElement).value).toBe(
      "80",
    );
    expect((screen.getByLabelText(fa.samples.cond.solvent) as HTMLInputElement).value).toBe(
      "اتانول",
    );
    expect((screen.getByLabelText(fa.samples.form.reagentName) as HTMLInputElement).value).toBe(
      "ZnCl2",
    );
    expect((screen.getByLabelText(fa.samples.form.reagentAmount) as HTMLInputElement).value).toBe(
      "2.5",
    );
    expect((screen.getByLabelText(fa.samples.form.reagentUnit) as HTMLInputElement).value).toBe(
      "g",
    );
    expect((screen.getByLabelText(fa.samples.notes) as HTMLTextAreaElement).value).toBe(
      "یادداشت اولیه",
    );
    expect(
      screen.getByRole("button", { name: fa.samples.status.planned, pressed: true }),
    ).toBeTruthy();
  });

  it("edit_hides_prefix_and_date", async () => {
    stubFetch({
      [`GET ${SAMPLES_PATH}/s1`]: { status: 200, body: makeSample() },
    });

    await renderRoute("/s/s1/edit");
    await screen.findByLabelText(fa.samples.material);

    expect(screen.queryByLabelText(fa.samples.form.prefix)).toBeNull();
    expect(screen.queryByLabelText(fa.samples.synthesisDate)).toBeNull();
  });

  it("edit_sends_only_changed_fields", async () => {
    const sample = makeSample({ notes: "قدیمی" });
    const stub = stubFetch({
      [`GET ${SAMPLES_PATH}/s1`]: { status: 200, body: sample },
      [`PATCH ${SAMPLES_PATH}/s1`]: {
        status: 200,
        body: { ...sample, notes: "جدید" },
      },
    });

    await renderRoute("/s/s1/edit");
    const notesInput = await screen.findByLabelText(fa.samples.notes);
    fireEvent.change(notesInput, { target: { value: "جدید" } });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      const patchCall = stub.calls.find((call) => call.method === "PATCH");
      expect(patchCall?.body).toEqual({ notes: "جدید" });
    });
  });

  it("edit_conditions_keeps_unknown_keys", async () => {
    const sample = makeSample({
      conditions: { catalyst: "Pt", temperature_c: 80 },
    });
    const stub = stubFetch({
      [`GET ${SAMPLES_PATH}/s1`]: { status: 200, body: sample },
      [`PATCH ${SAMPLES_PATH}/s1`]: {
        status: 200,
        body: { ...sample, conditions: { catalyst: "Pt", temperature_c: 90 } },
      },
    });

    await renderRoute("/s/s1/edit");
    const tempInput = await screen.findByLabelText(fa.samples.cond.temperature_c);
    fireEvent.change(tempInput, { target: { value: "90" } });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      const patchCall = stub.calls.find((call) => call.method === "PATCH");
      expect(patchCall?.body).toEqual({
        conditions: { catalyst: "Pt", temperature_c: 90 },
      });
    });
  });

  it("edit_without_changes_sends_nothing", async () => {
    const sample = makeSample();
    const stub = stubFetch({
      [`GET ${SAMPLES_PATH}/s1`]: { status: 200, body: sample },
      [`PATCH ${SAMPLES_PATH}/s1`]: { status: 200, body: sample },
    });

    await renderRoute("/s/s1/edit");
    await screen.findByLabelText(fa.samples.material);

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      expect(haptic.success).toHaveBeenCalled();
    });
    expect(stub.calls.filter((call) => call.method === "PATCH")).toHaveLength(0);
  });
});
