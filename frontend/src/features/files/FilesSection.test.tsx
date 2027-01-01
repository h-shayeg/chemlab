import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { FileOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { WebApp } from "../../telegram/sdk";
import { stubXhr } from "../../test/fakeXhr";
import { type RouteHandler, stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";
import { resetUploads } from "./uploadStore";

vi.mock("../../telegram/useMainButton", () => ({ useMainButton: vi.fn() }));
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
  sample_id: "s1",
  test_run_id: "r1",
  kind: "raw",
  source: "upload",
  original_name: "xrd.csv",
  thumbnail_url: null,
  caption: null,
  mime_type: "text/csv",
  size_bytes: 2048,
  status: "ready",
  uploaded_by: "someone-else",
  created_at: "2026-12-01T00:00:00Z",
  confirmed_at: "2026-12-01T00:00:00Z",
};

function stub(items: FileOut[] = [file], extra: Record<string, RouteHandler> = {}) {
  return stubFetch({
    [`GET ${base}/samples/s1`]: {
      status: 200,
      body: {
        id: "s1",
        project_id: "p1",
        code: "ZNO-1",
        material_name: "ZnO",
        status: "done",
        synthesis_date: "2026-12-01",
        conditions: null,
        notes: null,
        parent_sample_id: null,
      },
    },
    [`GET ${base}/samples/s1/runs`]: { status: 200, body: { items: [], next_cursor: null } },
    [`GET ${base}/files`]: { status: 200, body: { items, next_cursor: null } },
    ...extra,
  });
}

describe("files_section", () => {
  beforeEach(() => {
    stubXhr();
    vi.mocked(WebApp.downloadFile).mockClear();
  });

  afterEach(() => {
    resetUploads();
    clearToken();
    vi.unstubAllGlobals();
  });

  it("lists_files_of_the_sample", async () => {
    const { calls } = stub();
    await renderRoute("/s/s1");
    expect(await screen.findByText("xrd.csv")).toBeTruthy();
    expect(screen.getByText(new RegExp(fa.files.runFile))).toBeTruthy();
    const list = calls.find((call) => call.url.pathname === `${base}/files`);
    expect(list?.url.searchParams.get("sample_id")).toBe("s1");
  });

  it("shows_a_preview_and_drops_it_when_it_cannot_load", async () => {
    stub([{ ...file, thumbnail_url: "https://store.test/preview" }]);
    await renderRoute("/s/s1");
    await screen.findByText("xrd.csv");
    const preview = document.querySelector("img");
    expect(preview?.getAttribute("src")).toBe("https://store.test/preview");
    fireEvent.error(preview as HTMLImageElement);
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText("xrd.csv")).toBeTruthy();
  });

  it("downloads_through_telegram", async () => {
    stub([file], {
      [`GET ${base}/files/f1/download`]: {
        status: 200,
        body: { url: "https://store.test/get", expires_in: 300 },
      },
    });
    await renderRoute("/s/s1");
    fireEvent.click(await screen.findByRole("button", { name: fa.files.download }));
    await waitFor(() => {
      expect(WebApp.downloadFile).toHaveBeenCalledWith({
        url: "https://store.test/get",
        file_name: "xrd.csv",
      });
    });
  });

  it("deletes_after_confirmation", async () => {
    vi.mocked(WebApp.showConfirm).mockImplementation((_msg, cb) => cb?.(true));
    const { calls } = stub([file], { [`DELETE ${base}/files/f1`]: { status: 204 } });
    await renderRoute("/s/s1");
    fireEvent.click(await screen.findByRole("button", { name: fa.files.delete }));
    await waitFor(() => {
      expect(calls.some((call) => call.method === "DELETE")).toBe(true);
    });
  });

  it("member_cannot_delete_someone_elses_file", async () => {
    stub();
    await renderRoute("/s/s1", { role: "member" });
    await screen.findByText("xrd.csv");
    expect(screen.queryByRole("button", { name: fa.files.delete })).toBeNull();
    expect(screen.getByLabelText(fa.files.add)).toBeTruthy();
  });

  it("viewer_cannot_add", async () => {
    stub([]);
    await renderRoute("/s/s1", { role: "viewer" });
    expect(await screen.findByText(fa.files.empty)).toBeTruthy();
    expect(screen.queryByLabelText(fa.files.add)).toBeNull();
  });

  it("shows_a_picked_file_as_uploading", async () => {
    stub([], {
      [`POST ${base}/files/presign`]: {
        status: 201,
        body: { file_id: "f2", upload_url: "https://store.test/put", headers: {}, expires_in: 900 },
      },
    });
    await renderRoute("/s/s1");
    fireEvent.change(await screen.findByLabelText(fa.files.add), {
      target: { files: [new File(["abc"], "new.txt")] },
    });
    expect(await screen.findByRole("progressbar", { name: "new.txt" })).toBeTruthy();
    expect(screen.getByRole("button", { name: fa.files.cancel })).toBeTruthy();
  });
});
