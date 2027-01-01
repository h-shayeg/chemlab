import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Role } from "../../api/types";
import { fa } from "../../i18n/fa";
import { isoToLocalInput } from "../../lib/format";
import { confirm } from "../../telegram/confirm";
import { useMainButton } from "../../telegram/useMainButton";
import { type RouteHandler, stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";

vi.mock("../../telegram/useMainButton", () => ({ useMainButton: vi.fn() }));
vi.mock("../../telegram/useBackButton", () => ({ useBackButton: vi.fn() }));
vi.mock("../../telegram/confirm", () => ({ confirm: vi.fn() }));
vi.mock("../../telegram/haptics", () => ({
  haptic: { tap: vi.fn(), success: vi.fn(), error: vi.fn() },
}));

const TEST_TYPES = [
  {
    code: "FTIR",
    category: "spectroscopy",
    name_en: "FTIR",
    name_fa: "طیف‌سنجی FTIR",
    metadata_schema: {
      type: "object",
      properties: {
        scans: { type: "integer", title: "تعداد اسکن" },
        mode: { type: "string", enum: ["ATR", "KBr"], title: "حالت" },
      },
    },
    schema_version: 1,
    sort_order: 1,
  },
];

const SAMPLE = { id: "s1", project_id: "p1", code: "ZNO-261215-B1" };

function makeRun(overrides: Record<string, unknown> = {}) {
  return {
    id: "r1",
    sample_id: "s1",
    test_type_code: "FTIR",
    run_at: "2026-12-15T12:00:42Z",
    status: "valid",
    parent_run_id: null,
    lineage_root_id: "r1",
    attempt_no: 1,
    instrument: "Bruker Alpha",
    operator: "علی",
    notes: "یادداشت آزمون",
    metadata: { scans: 32, mode: "ATR", legacy: true },
    schema_version: 1,
    created_by: "u1",
    created_at: "2026-12-15T12:00:00Z",
    updated_at: "2026-12-15T12:00:00Z",
    ...overrides,
  };
}

const R1 = makeRun();
const R2 = makeRun({ id: "r2", parent_run_id: "r1", attempt_no: 2, status: "pending" });

const url = (path: string) => `/api/v1/w/${TEST_WORKSPACE_ID}${path}`;

function setup(lineage: unknown[], extra: Record<string, RouteHandler> = {}) {
  const runs = Object.fromEntries(
    [R1, R2].flatMap((run) => [
      [`GET ${url(`/runs/${run.id}`)}`, { status: 200, body: run }],
      [`GET ${url(`/runs/${run.id}/lineage`)}`, { status: 200, body: lineage }],
    ]),
  );
  return stubFetch({
    ...runs,
    "GET /api/v1/test-types": { status: 200, body: TEST_TYPES },
    [`GET ${url("/samples/s1")}`]: { status: 200, body: SAMPLE },
    ...extra,
  });
}

async function open(path: string, role: Role = "owner") {
  return await renderRoute(path, { role });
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

async function save() {
  await act(async () => {
    lastButton().onClick();
  });
}

beforeEach(() => {
  vi.mocked(confirm).mockResolvedValue(true);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

describe("run page actions", () => {
  it.each([
    ["viewer", false, false],
    ["member", true, false],
    ["admin", true, true],
  ] as const)("shows the buttons a %s may use", async (role, edit, remove) => {
    setup([R1]);
    await open("/r/r1", role);
    await screen.findByText("طیف‌سنجی FTIR");
    expect(Boolean(screen.queryByRole("button", { name: fa.common.edit }))).toBe(edit);
    expect(Boolean(screen.queryByRole("button", { name: fa.runs.rerun.button }))).toBe(edit);
    expect(Boolean(screen.queryByRole("button", { name: fa.runs.delete }))).toBe(remove);
  });

  it("hides the attempts of a run that was never repeated", async () => {
    setup([R1]);
    await open("/r/r1");
    await screen.findByText("طیف‌سنجی FTIR");
    expect(screen.queryByText(fa.runs.lineage.title)).not.toBeInTheDocument();
    expect(screen.queryByText(fa.runs.attemptLabel)).not.toBeInTheDocument();
  });

  it("lists the attempts, marks the current one and opens another in its place", async () => {
    setup([R1, R2]);
    const { router } = await open("/r/r2");
    await screen.findByText(fa.runs.lineage.title);
    const list = within(screen.getByRole("list"));
    expect(list.getByText(fa.runs.lineage.current).closest("[aria-current]")).not.toBeNull();
    expect(list.queryByText(fa.runs.repeatOf(1))).not.toBeInTheDocument();
    expect(list.getAllByRole("button")).toHaveLength(1);

    fireEvent.click(list.getByRole("button"));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/r/r1");
    });
    expect(router.state.historyAction).toBe("REPLACE");
  });

  it("names the parent when two attempts share a number", async () => {
    setup([R1, R2, makeRun({ id: "r3", parent_run_id: "r1", attempt_no: 2 })]);
    await open("/r/r1");
    await screen.findByText(fa.runs.lineage.title);
    expect(screen.getAllByText(fa.runs.repeatOf(1))).toHaveLength(2);
  });

  it("deletes after confirmation and leaves the page", async () => {
    const stub = setup([R1], { [`DELETE ${url("/runs/r1")}`]: { status: 204 } });
    const { router } = await open("/r/r1");
    fireEvent.click(await screen.findByRole("button", { name: fa.runs.delete }));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s1");
    });
    expect(confirm).toHaveBeenCalledWith(fa.runs.confirmDelete);
    const reads = stub.calls.filter(
      (c) => c.method === "GET" && c.url.pathname === url("/runs/r1"),
    );
    expect(reads).toHaveLength(1);
  });

  it("does not delete when the user cancels", async () => {
    vi.mocked(confirm).mockResolvedValue(false);
    const stub = setup([R1]);
    await open("/r/r1");
    await act(async () => {
      fireEvent.click(await screen.findByRole("button", { name: fa.runs.delete }));
    });
    expect(stub.calls.some((call) => call.method === "DELETE")).toBe(false);
  });

  it("explains a refused delete and reloads the attempts", async () => {
    let lineageReads = 0;
    setup([R1], {
      [`GET ${url("/runs/r1/lineage")}`]: () => {
        lineageReads += 1;
        return { status: 200, body: lineageReads === 1 ? [R1] : [R1, R2] };
      },
      [`DELETE ${url("/runs/r1")}`]: {
        status: 409,
        body: { error: { code: "CONFLICT", message: "Run has reruns" } },
      },
    });
    await open("/r/r1");
    fireEvent.click(await screen.findByRole("button", { name: fa.runs.delete }));

    expect(await screen.findByRole("alert")).toHaveTextContent(fa.runs.hasReruns);
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: fa.runs.delete })).not.toBeInTheDocument();
    });
    expect(screen.getAllByText(fa.runs.hasReruns)).toHaveLength(1);
  });

  it("offers no delete while a rerun exists", async () => {
    setup([R1, R2]);
    await open("/r/r1");
    expect(await screen.findByText(fa.runs.hasReruns)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: fa.runs.delete })).not.toBeInTheDocument();
  });
});

describe("edit form", () => {
  async function openEdit() {
    const stub = setup([R1], { [`PATCH ${url("/runs/r1")}`]: { status: 200, body: R1 } });
    const result = await open("/r/r1/edit", "member");
    await screen.findByText(fa.runs.edit.typeFixed);
    const patch = () => stub.calls.find((call) => call.method === "PATCH")?.body;
    return { ...result, patch };
  }

  it("starts from the saved values and cannot be saved unchanged", async () => {
    await openEdit();
    expect(screen.getByLabelText(fa.runs.instrument)).toHaveValue("Bruker Alpha");
    expect(screen.getByLabelText(fa.runs.runAt)).toHaveValue(isoToLocalInput(R1.run_at));
    expect(screen.getByLabelText("تعداد اسکن")).toHaveValue("32");
    expect(screen.getByLabelText("حالت")).toHaveValue("ATR");
    expect(screen.queryByLabelText(fa.runs.form.typeLabel)).not.toBeInTheDocument();
    expect(lastButton().enabled).toBe(false);
  });

  it("sends only the changed fields", async () => {
    const { patch, router } = await openEdit();
    await type(fa.runs.operator, "");
    await waitFor(() => {
      expect(lastButton().enabled).toBe(true);
    });
    await save();
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/r/r1");
    });
    expect(patch()).toEqual({ operator: null });
  });

  it("sends the whole metadata, keeping keys it cannot show", async () => {
    const { patch } = await openEdit();
    await type("تعداد اسکن", "64");
    await type("حالت", "");
    await save();
    await waitFor(() => {
      expect(patch()).toEqual({ metadata: { scans: 64, legacy: true } });
    });
  });
});

describe("rerun form", () => {
  async function openRerun(status = 201) {
    const body = status === 201 ? R2 : { error: { code: "CONFLICT", message: "archived" } };
    const stub = setup([R1], { [`POST ${url("/runs/r1/rerun")}`]: { status, body } });
    const result = await open("/r/r1/repeat", "member");
    await screen.findByText(fa.runs.rerun.copied(1));
    const sent = () => stub.calls.find((call) => call.method === "POST")?.body;
    return { ...result, sent };
  }

  it("copies the settings but not the outcome", async () => {
    const { sent, router } = await openRerun();
    expect(screen.getByLabelText(fa.runs.instrument)).toHaveValue("Bruker Alpha");
    expect(screen.getByLabelText(fa.samples.notes)).toHaveValue("");
    expect(screen.getByRole("button", { name: fa.runs.status.pending })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await waitFor(() => {
      expect(lastButton().enabled).toBe(true);
    });
    await save();
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/r/r2");
    });
    expect(router.state.historyAction).toBe("REPLACE");
    expect(sent()).toMatchObject({
      status: "pending",
      instrument: "Bruker Alpha",
      operator: "علی",
      notes: null,
      metadata: { scans: 32, mode: "ATR", legacy: true },
    });
  });

  it("shows the previous value of a changed setting and sends a cleared field as null", async () => {
    const { sent } = await openRerun();
    expect(screen.queryByText(/تلاش ۱:/)).not.toBeInTheDocument();
    await type("تعداد اسکن", "64");
    expect(screen.getByText(/تلاش ۱:/)).toHaveTextContent("32");
    await type(fa.runs.instrument, "");
    await save();
    await waitFor(() => {
      expect(sent()).toMatchObject({ instrument: null, metadata: { scans: 64 } });
    });
  });

  it("explains that an archived project takes no rerun", async () => {
    await openRerun(409);
    await save();
    expect(await screen.findByRole("alert")).toHaveTextContent(fa.runs.form.projectArchived);
  });
});
