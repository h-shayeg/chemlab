import { act, cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
import { stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";

const mainButton = vi.hoisted(() => ({ calls: [] as Array<{ text: string; click: () => void }> }));

vi.mock("../../telegram/useMainButton", () => ({
  useMainButton: vi.fn((text: string, click: () => void) => {
    mainButton.calls.push({ text, click });
  }),
}));
vi.mock("../../telegram/useBackButton", () => ({ useBackButton: vi.fn() }));
vi.mock("../../telegram/sdk", async () => {
  const { createFakeWebApp } = await import("../../test/fakeWebApp");
  return { WebApp: createFakeWebApp() };
});

const PROJECT = "11111111-1111-1111-1111-111111111111";
const REPORTS = `/api/v1/w/${TEST_WORKSPACE_ID}/reports`;

function report(over: Record<string, unknown>) {
  return {
    id: "r1",
    scope_type: "project",
    scope_id: PROJECT,
    format: "pdf",
    status: "done",
    error: null,
    file_id: "f1",
    download_url: null,
    created_by: "someone-else",
    created_at: "2026-12-20T10:00:00Z",
    finished_at: "2026-12-20T10:00:05Z",
    ...over,
  };
}

describe("report_page", () => {
  beforeEach(() => {
    clearToken();
    mainButton.calls.length = 0;
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("asks for the chosen format and shows it being made", async () => {
    const list: unknown[] = [];
    const stub = stubFetch({
      [`GET ${REPORTS}`]: () => ({ status: 200, body: [...list] }),
      [`POST ${REPORTS}`]: () => {
        list.unshift(report({ format: "docx", status: "queued", file_id: null }));
        return { status: 202, body: list[0] };
      },
    });
    await renderRoute(`/report/project/${PROJECT}`, { role: "member" });
    await screen.findByText(fa.reports.empty);

    fireEvent.click(screen.getByRole("button", { name: fa.reports.formats.docx }));
    await act(async () => {
      mainButton.calls.at(-1)?.click();
    });

    expect(await screen.findByRole("status")).toHaveTextContent(fa.reports.making);
    const post = stub.calls.find((c) => c.method === "POST");
    expect(post?.body).toEqual({ scope_type: "project", scope_id: PROJECT, format: "docx" });
  });

  it("lets a viewer download but not create or delete, and hides old failures", async () => {
    stubFetch({
      [`GET ${REPORTS}`]: {
        status: 200,
        body: [report({}), report({ id: "r0", status: "failed", error: "internal" })],
      },
    });
    await renderRoute(`/report/project/${PROJECT}`, { role: "viewer" });

    await screen.findByRole("button", { name: fa.files.download });
    expect(screen.queryByRole("button", { name: fa.files.delete })).toBeNull();
    expect(screen.queryByText(fa.reports.failure.other)).toBeNull();
    expect(mainButton.calls).toHaveLength(0);
  });

  it("says why the latest report failed", async () => {
    stubFetch({
      [`GET ${REPORTS}`]: {
        status: 200,
        body: [report({ status: "failed", error: "too_large", file_id: null })],
      },
    });
    await renderRoute(`/report/project/${PROJECT}`, { role: "viewer" });

    await screen.findByText(fa.reports.failure.too_large);
  });
});
