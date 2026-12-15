import type { InfiniteData } from "@tanstack/react-query";
import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { PageProjectOut, ProjectOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { WebApp } from "../../telegram/sdk";
import { type StubResponse, stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";
import { projectKeys } from "./api";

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

function makeProject(overrides: Partial<ProjectOut> = {}): ProjectOut {
  return {
    id: "p-1",
    title: "پروژه اول",
    description: "توضیح اولیه",
    status: "active",
    created_by: "01950000-0000-7000-8000-000000000001",
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    ...overrides,
  };
}

const PROJECTS_PATH = `/api/v1/w/${TEST_WORKSPACE_ID}/projects`;

describe("project_form", () => {
  beforeEach(() => {
    clearToken();
    mainButtonCalls.length = 0;
    vi.clearAllMocks();
    vi.mocked(WebApp.isVersionAtLeast).mockReturnValue(true);
    vi.mocked(WebApp.showConfirm).mockReset();
  });

  afterEach(() => {
    cleanup();
    clearToken();
    vi.unstubAllGlobals();
  });

  it("create_posts_title_and_opens_project", async () => {
    const created = makeProject({ id: "p-created", title: "سنتز جدید", description: null });
    const stub = stubFetch({
      [`POST ${PROJECTS_PATH}`]: { status: 201, body: created },
      [`GET ${PROJECTS_PATH}/${created.id}`]: { status: 200, body: created },
    });

    const { router } = await renderRoute("/new/project");

    fireEvent.change(screen.getByLabelText(fa.projects.title), {
      target: { value: "سنتز جدید" },
    });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/p/p-created");
    });
    const postCall = stub.calls.find((call) => call.method === "POST");
    expect(postCall?.body).toEqual({ title: "سنتز جدید", description: null });
  });

  it("create_shows_temporary_item_then_rolls_back_on_error", async () => {
    const existing = makeProject({ id: "p-existing", title: "پروژه موجود" });
    let resolvePost: ((value: StubResponse) => void) | undefined;

    stubFetch({
      [`GET ${PROJECTS_PATH}`]: {
        status: 200,
        body: { items: [existing], next_cursor: null },
      },
      [`POST ${PROJECTS_PATH}`]: () =>
        new Promise<StubResponse>((resolve) => {
          resolvePost = resolve;
        }),
    });

    const { queryClient } = await renderRoute("/");
    expect(await screen.findByText("پروژه موجود")).toBeTruthy();

    act(() => {
      latestMainButton()?.onClick();
    });
    const titleInput = await screen.findByLabelText(fa.projects.title);
    fireEvent.change(titleInput, { target: { value: "پروژه موقت" } });

    await waitFor(() => {
      expect(latestMainButton()?.text).toBe(fa.common.save);
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    const listKey = projectKeys.list(TEST_WORKSPACE_ID, "active");
    await waitFor(() => {
      const cached = queryClient.getQueryData<InfiniteData<PageProjectOut>>(listKey);
      expect(cached?.pages[0]?.items[0]?.id.startsWith("temp-")).toBe(true);
      expect(cached?.pages[0]?.items[0]?.title).toBe("پروژه موقت");
    });

    resolvePost?.({
      status: 500,
      body: { error: { code: "INTERNAL", message: "failed" } },
    });

    expect(await screen.findByText(fa.common.saveFailed)).toBeTruthy();
    const rolledBack = queryClient.getQueryData<InfiniteData<PageProjectOut>>(listKey);
    expect(rolledBack?.pages[0]?.items).toEqual([existing]);
  });

  it("empty_title_disables_main_button", async () => {
    await renderRoute("/new/project");

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(false);
    });

    const titleInput = screen.getByLabelText(fa.projects.title);
    fireEvent.change(titleInput, { target: { value: "آزمایش" } });
    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });

    fireEvent.change(titleInput, { target: { value: "   " } });
    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(false);
    });
  });

  it("server_422_shows_message_under_title", async () => {
    stubFetch({
      [`POST ${PROJECTS_PATH}`]: {
        status: 422,
        body: {
          error: {
            code: "VALIDATION_ERROR",
            message: "Invalid input",
            details: [{ loc: ["body", "title"], msg: "عنوان تکراری است" }],
          },
        },
      },
    });

    await renderRoute("/new/project");
    fireEvent.change(screen.getByLabelText(fa.projects.title), {
      target: { value: "عنوان تکراری" },
    });

    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    expect(await screen.findByText("عنوان تکراری است")).toBeTruthy();
    expect(screen.queryByText(fa.common.saveFailed)).toBeNull();
  });

  it("edit_patches_changed_fields", async () => {
    const project = makeProject({ id: "p-1", title: "قدیمی", description: "توضیح ثابت" });
    const stub = stubFetch({
      [`GET ${PROJECTS_PATH}/p-1`]: { status: 200, body: project },
      [`PATCH ${PROJECTS_PATH}/p-1`]: {
        status: 200,
        body: { ...project, title: "جدید" },
      },
    });

    await renderRoute("/p/p-1/edit");
    const titleInput = (await screen.findByLabelText(fa.projects.title)) as HTMLInputElement;
    expect(titleInput.value).toBe("قدیمی");

    fireEvent.change(titleInput, { target: { value: "جدید" } });
    await waitFor(() => {
      expect(latestMainButton()?.options?.enabled).toBe(true);
    });
    act(() => {
      latestMainButton()?.onClick();
    });

    await waitFor(() => {
      const patchCall = stub.calls.find((call) => call.method === "PATCH");
      expect(patchCall?.body).toEqual({ title: "جدید" });
    });
  });

  it("archive_asks_confirm_then_patches_status", async () => {
    const project = makeProject({ id: "p-1", status: "active" });
    vi.mocked(WebApp.showConfirm).mockImplementation((_msg, cb) => {
      cb?.(true);
    });
    const stub = stubFetch({
      [`GET ${PROJECTS_PATH}/p-1`]: { status: 200, body: project },
      [`PATCH ${PROJECTS_PATH}/p-1`]: {
        status: 200,
        body: { ...project, status: "archived" },
      },
    });

    await renderRoute("/p/p-1/edit", { role: "member" });
    fireEvent.click(await screen.findByRole("button", { name: fa.projects.archive }));

    expect(WebApp.showConfirm).toHaveBeenCalledWith(
      fa.projects.confirmArchive,
      expect.any(Function),
    );
    await waitFor(() => {
      const patchCall = stub.calls.find((call) => call.method === "PATCH");
      expect(patchCall?.body).toEqual({ status: "archived" });
    });
  });

  it("archive_cancelled_sends_nothing", async () => {
    const project = makeProject({ id: "p-1", status: "active" });
    vi.mocked(WebApp.showConfirm).mockImplementation((_msg, cb) => {
      cb?.(false);
    });
    const stub = stubFetch({
      [`GET ${PROJECTS_PATH}/p-1`]: { status: 200, body: project },
      [`PATCH ${PROJECTS_PATH}/p-1`]: { status: 200, body: project },
    });

    await renderRoute("/p/p-1/edit");
    fireEvent.click(await screen.findByRole("button", { name: fa.projects.archive }));

    expect(WebApp.showConfirm).toHaveBeenCalledWith(
      fa.projects.confirmArchive,
      expect.any(Function),
    );
    expect(stub.calls.filter((call) => call.method === "PATCH")).toHaveLength(0);
  });

  it("delete_hidden_for_member", async () => {
    stubFetch({
      [`GET ${PROJECTS_PATH}/p-1`]: { status: 200, body: makeProject() },
    });

    await renderRoute("/p/p-1/edit", { role: "member" });
    await screen.findByRole("button", { name: fa.projects.archive });

    expect(screen.queryByRole("button", { name: fa.projects.delete })).toBeNull();
  });

  it("delete_confirmed_deletes_and_goes_home", async () => {
    vi.mocked(WebApp.showConfirm).mockImplementation((_msg, cb) => {
      cb?.(true);
    });
    const stub = stubFetch({
      [`GET ${PROJECTS_PATH}/p-1`]: { status: 200, body: makeProject() },
      [`DELETE ${PROJECTS_PATH}/p-1`]: { status: 204 },
      [`GET ${PROJECTS_PATH}`]: { status: 200, body: { items: [], next_cursor: null } },
    });

    const { router } = await renderRoute("/p/p-1/edit", { role: "admin" });
    fireEvent.click(await screen.findByRole("button", { name: fa.projects.delete }));

    expect(WebApp.showConfirm).toHaveBeenCalledWith(
      fa.projects.confirmDelete,
      expect.any(Function),
    );
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/");
    });
    expect(stub.calls.some((call) => call.method === "DELETE")).toBe(true);
  });
});
