import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
import { useMainButton } from "../../telegram/useMainButton";
import { type StubResponse, stubFetch } from "../../test/fetchStub";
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

function testType(code: string, category: string, properties: Record<string, unknown>) {
  return {
    code,
    category,
    name_en: code,
    name_fa: `آزمون ${code}`,
    metadata_schema: { type: "object", properties },
    schema_version: 1,
    allowed_extensions: [],
    is_active: true,
  };
}

const MODE = { type: "string", enum: ["ATR", "KBr"], title: "حالت" };

const TEST_TYPES = [
  testType("FTIR", "spectroscopy", {
    scans: { type: "integer", minimum: 1, title: "تعداد اسکن" },
    mode: MODE,
    resolution_cm1: { type: "number" },
  }),
  testType("EDS", "microscopy", {
    elements: { type: "array", items: { type: "string" }, title: "عنصرها" },
    mode: MODE,
  }),
  testType("BET", "structural", {}),
];

const SAMPLE = {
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
};

const CREATED = {
  id: "r-new",
  sample_id: "s1",
  test_type_code: "FTIR",
  run_at: "2026-12-15T07:00:00Z",
  status: "pending",
  attempt_no: 1,
  parent_run_id: null,
  instrument: null,
  operator: null,
  notes: null,
  metadata: {},
  created_by: "01950000-0000-7000-8000-000000000001",
  created_at: "2026-12-15T07:00:00Z",
  updated_at: "2026-12-15T07:00:00Z",
};

const CREATE_URL = `POST /api/v1/w/${TEST_WORKSPACE_ID}/runs`;

async function openForm(create: StubResponse = { status: 201, body: CREATED }) {
  const stub = stubFetch({
    [`GET /api/v1/w/${TEST_WORKSPACE_ID}/samples/s1`]: { status: 200, body: SAMPLE },
    "GET /api/v1/test-types": { status: 200, body: TEST_TYPES },
    [CREATE_URL]: create,
  });
  const result = await renderRoute("/s/s1/new-run", { role: "member" });
  await screen.findByLabelText(fa.runs.form.typeLabel);
  const body = () => stub.calls.find((call) => call.method === "POST")?.body;
  return { ...result, stub, body };
}

const lastButton = () => {
  const call = vi.mocked(useMainButton).mock.calls.at(-1);
  if (!call) {
    throw new Error("MainButton was not used");
  }
  return { onClick: call[1], enabled: call[2]?.enabled };
};

async function type(label: string, value: string) {
  await act(async () => {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  });
}

const chooseType = (code: string) => type(fa.runs.form.typeLabel, code);

async function save() {
  await act(async () => {
    lastButton().onClick();
  });
}

async function savedBody(body: () => unknown) {
  await save();
  await waitFor(() => {
    expect(body()).toBeDefined();
  });
  return body() as Record<string, unknown>;
}

describe("run_form_page", () => {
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

  it("create_posts_run_and_opens_it", async () => {
    const { router, body } = await openForm();
    await chooseType("FTIR");

    expect(await savedBody(body)).toMatchObject({
      sample_id: "s1",
      test_type_code: "FTIR",
      status: "pending",
      instrument: null,
      operator: null,
      notes: null,
    });
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/r/r-new");
    });
  });

  it("main_button_disabled_until_type_chosen", async () => {
    await openForm();
    expect(lastButton().enabled).toBe(false);

    await chooseType("FTIR");

    await waitFor(() => {
      expect(lastButton().enabled).toBe(true);
    });
  });

  it("fields_follow_selected_type", async () => {
    await openForm();
    await chooseType("FTIR");
    expect(screen.getByLabelText("تعداد اسکن")).toBeTruthy();

    await chooseType("EDS");

    expect(screen.queryByLabelText("تعداد اسکن")).toBeNull();
    expect(screen.getByLabelText("عنصرها")).toBeTruthy();
  });

  it("switching_type_drops_old_settings", async () => {
    const { body } = await openForm();
    await chooseType("FTIR");
    await type("تعداد اسکن", "16");
    await type("حالت", "KBr");

    await chooseType("EDS");
    expect((screen.getByLabelText("حالت") as HTMLSelectElement).value).toBe("");

    expect((await savedBody(body)).metadata).toEqual({});
  });

  it("persian_digits_are_sent_as_numbers", async () => {
    const { body } = await openForm();
    await chooseType("FTIR");
    await type("تعداد اسکن", "۱۶");

    expect((await savedBody(body)).metadata).toEqual({ scans: 16 });
  });

  it("integer_field_rejects_fraction", async () => {
    await openForm();
    await chooseType("FTIR");

    await type("تعداد اسکن", "1.5");

    expect(await screen.findByText(fa.runs.form.integerOnly)).toBeTruthy();
    expect(lastButton().enabled).toBe(false);
  });

  it("minimum_is_enforced", async () => {
    await openForm();
    await chooseType("FTIR");

    await type("تعداد اسکن", "0");

    expect(await screen.findByText(fa.runs.form.min(1))).toBeTruthy();
    expect(lastButton().enabled).toBe(false);
  });

  it("list_field_is_sent_as_array", async () => {
    const { body } = await openForm();
    await chooseType("EDS");
    await type("عنصرها", "Zn، O, C");

    expect((await savedBody(body)).metadata).toEqual({ elements: ["Zn", "O", "C"] });
  });

  it("empty_settings_are_not_sent", async () => {
    const { body } = await openForm();
    await chooseType("FTIR");

    expect((await savedBody(body)).metadata).toEqual({});
  });

  it("run_at_is_sent_as_utc_iso", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 15, 9, 5));
    const { body } = await openForm();
    await chooseType("FTIR");
    expect((screen.getByLabelText(fa.runs.runAt) as HTMLInputElement).value).toBe(
      "2026-12-15T09:05",
    );

    await type(fa.runs.runAt, "2026-12-15T10:30");

    expect((await savedBody(body)).run_at).toBe(new Date(2026, 11, 15, 10, 30).toISOString());
  });

  it("type_without_settings_shows_hint", async () => {
    const { body } = await openForm();

    await chooseType("BET");

    expect(screen.getByText(fa.runs.form.noSettings)).toBeTruthy();
    expect((await savedBody(body)).metadata).toEqual({});
  });

  it("server_422_on_setting_shows_under_field", async () => {
    await openForm({
      status: 422,
      body: {
        error: {
          code: "VALIDATION_ERROR",
          message: "Invalid metadata",
          details: [{ loc: ["body", "metadata", "scans"], msg: "خطای سرور" }],
        },
      },
    });
    await chooseType("FTIR");

    await save();

    expect(await screen.findByText("خطای سرور")).toBeTruthy();
    expect(screen.getByLabelText("تعداد اسکن").getAttribute("aria-invalid")).toBe("true");
  });

  it("archived_project_shows_message", async () => {
    await openForm({
      status: 409,
      body: { error: { code: "CONFLICT", message: "Project archived" } },
    });
    await chooseType("FTIR");

    await save();

    expect(await screen.findByText(fa.runs.form.projectArchived)).toBeTruthy();
  });

  it("new_run_page_needs_no_second_request", async () => {
    const { stub, body } = await openForm();
    await chooseType("FTIR");
    await savedBody(body);

    expect(await screen.findByText(fa.runs.details)).toBeTruthy();
    expect(stub.calls.some((call) => call.url.pathname.endsWith("/runs/r-new"))).toBe(false);
  });
});
