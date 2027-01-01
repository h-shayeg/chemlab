import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { FileOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { type RouteHandler, stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";

const mainButton = vi.hoisted(() => ({ click: () => {}, text: "" }));

vi.mock("../../telegram/useMainButton", () => ({
  useMainButton: vi.fn((text: string, click: () => void) => {
    mainButton.text = text;
    mainButton.click = click;
  }),
}));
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
  sample_id: null,
  test_run_id: null,
  kind: "other",
  source: "bot",
  original_name: "xrd.csv",
  caption: "بعد از کلسینه",
  mime_type: "text/csv",
  size_bytes: 2048,
  status: "ready",
  uploaded_by: "01950000-0000-7000-8000-000000000001",
  created_at: "2026-12-01T00:00:00Z",
  confirmed_at: "2026-12-01T00:00:00Z",
};

function stub(extra: Record<string, RouteHandler> = {}) {
  let items = [file];
  return stubFetch({
    [`GET ${base}/inbox`]: () => ({ status: 200, body: { items, next_cursor: null } }),
    [`GET ${base}/projects`]: {
      status: 200,
      body: { items: [{ id: "p1", title: "کاتالیست", status: "active" }], next_cursor: null },
    },
    [`GET ${base}/projects/p1/samples`]: {
      status: 200,
      body: {
        items: [{ id: "s1", code: "ZNO-1", material_name: "ZnO" }],
        next_cursor: null,
      },
    },
    [`GET ${base}/samples/s1/runs`]: {
      status: 200,
      body: {
        items: [{ id: "r1", test_type_code: "XRD", run_at: "2026-12-02T10:00:00Z", attempt_no: 1 }],
        next_cursor: null,
      },
    },
    "GET /api/v1/test-types": { status: 200, body: [] },
    [`POST ${base}/files/f1/assign`]: () => {
      items = [];
      return { status: 200, body: { ...file, sample_id: "s1" } };
    },
    ...extra,
  });
}

async function choose(label: string, value: string) {
  const select = await screen.findByLabelText(label);
  await waitFor(() => {
    expect(select.querySelector(`option[value="${value}"]`)).not.toBeNull();
  });
  fireEvent.change(select, { target: { value } });
}

async function openForm() {
  fireEvent.click(await screen.findByRole("button", { name: fa.inbox.assign }));
  await choose(fa.inbox.project, "p1");
  await choose(fa.inbox.sample, "s1");
}

describe("inbox_page", () => {
  beforeEach(() => {
    mainButton.text = "";
  });

  afterEach(() => {
    clearToken();
    vi.unstubAllGlobals();
  });

  it("attaches_a_file_to_a_sample_and_it_leaves_the_inbox", async () => {
    const { calls } = stub();
    await renderRoute("/inbox");
    expect(await screen.findByText("بعد از کلسینه")).toBeTruthy();

    await openForm();
    expect(mainButton.text).toBe(fa.inbox.submit);
    await act(async () => {
      mainButton.click();
    });

    expect(await screen.findByText(fa.inbox.attached("xrd.csv", "ZNO-1"))).toBeTruthy();
    expect(await screen.findByText(fa.inbox.empty)).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.body).toEqual({ sample_id: "s1" });
  });

  it("attaches_a_file_to_a_test_run", async () => {
    const { calls } = stub();
    await renderRoute("/inbox");
    await openForm();
    await choose(fa.inbox.target, "r1");
    await act(async () => {
      mainButton.click();
    });

    expect(await screen.findByText(fa.inbox.empty)).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.body).toEqual({ test_run_id: "r1" });
  });

  it("keeps_the_file_and_says_so_when_attaching_fails", async () => {
    stub({
      [`POST ${base}/files/f1/assign`]: {
        status: 409,
        body: { error: { code: "CONFLICT", message: "Project is archived" } },
      },
    });
    await renderRoute("/inbox");
    await openForm();
    await act(async () => {
      mainButton.click();
    });

    expect(await screen.findByText(fa.inbox.failed)).toBeTruthy();
    expect(screen.getByText("xrd.csv")).toBeTruthy();
  });

  it("is_reached_from_the_projects_page", async () => {
    stub({ [`GET ${base}/projects`]: { status: 200, body: { items: [], next_cursor: null } } });
    const { router } = await renderRoute("/");
    fireEvent.click(await screen.findByRole("button", { name: fa.inbox.title }));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/inbox");
    });
  });
});
