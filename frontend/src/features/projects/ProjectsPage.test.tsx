import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import type { ProjectOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";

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

function makeProject(overrides: Partial<ProjectOut> = {}): ProjectOut {
  return {
    id: "01950000-0000-7000-8000-000000000101",
    title: "کاتالیست مس",
    description: "کاهش دی‌اکسید کربن",
    status: "active",
    created_by: "01950000-0000-7000-8000-000000000001",
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    ...overrides,
  };
}

const PROJECTS_URL = `GET /api/v1/w/${TEST_WORKSPACE_ID}/projects`;

describe("projects_list", () => {
  beforeEach(() => {
    clearToken();
    mainButtonCalls.length = 0;
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    clearToken();
    vi.unstubAllGlobals();
  });

  it("shows_active_projects", async () => {
    stubFetch({
      [PROJECTS_URL]: {
        status: 200,
        body: {
          items: [
            makeProject({ id: "p-1", title: "کاتالیست مس" }),
            makeProject({ id: "p-2", title: "الکترولیت جامد" }),
          ],
          next_cursor: null,
        },
      },
    });

    await renderRoute("/");

    expect(await screen.findByText("کاتالیست مس")).toBeTruthy();
    expect(screen.getByText("الکترولیت جامد")).toBeTruthy();
    expect(screen.getByText("سلام Hadi")).toBeTruthy();
  });

  it("shows_empty_state_without_projects", async () => {
    stubFetch({
      [PROJECTS_URL]: {
        status: 200,
        body: { items: [], next_cursor: null },
      },
    });

    await renderRoute("/");

    expect(await screen.findByText(fa.home.empty)).toBeTruthy();
  });

  it("archived_tab_requests_archived_status", async () => {
    const stub = stubFetch({
      [PROJECTS_URL]: (req) => {
        const status = req.url.searchParams.get("status");
        if (status === "archived") {
          return {
            status: 200,
            body: {
              items: [makeProject({ id: "p-arch", title: "پروژه قدیمی", status: "archived" })],
              next_cursor: null,
            },
          };
        }
        return {
          status: 200,
          body: { items: [makeProject()], next_cursor: null },
        };
      },
    });

    await renderRoute("/");
    expect(await screen.findByText("کاتالیست مس")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: fa.projects.archivedTab }));

    expect(await screen.findByText("پروژه قدیمی")).toBeTruthy();
    expect(stub.calls.some((call) => call.url.searchParams.get("status") === "archived")).toBe(
      true,
    );
  });

  it("load_more_requests_next_cursor", async () => {
    const stub = stubFetch({
      [PROJECTS_URL]: (req) => {
        const cursor = req.url.searchParams.get("cursor");
        if (cursor === "cur-2") {
          return {
            status: 200,
            body: {
              items: [makeProject({ id: "p-2", title: "پروژه دوم" })],
              next_cursor: null,
            },
          };
        }
        return {
          status: 200,
          body: {
            items: [makeProject({ id: "p-1", title: "پروژه اول" })],
            next_cursor: "cur-2",
          },
        };
      },
    });

    await renderRoute("/");
    expect(await screen.findByText("پروژه اول")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: fa.common.loadMore }));

    expect(await screen.findByText("پروژه دوم")).toBeTruthy();
    expect(stub.calls.some((call) => call.url.searchParams.get("cursor") === "cur-2")).toBe(true);
    expect(screen.queryByRole("button", { name: fa.common.loadMore })).toBeNull();
  });

  it("tap_opens_project_page", async () => {
    const project = makeProject({ id: "p-open", title: "پروژه باز" });
    stubFetch({
      [PROJECTS_URL]: {
        status: 200,
        body: { items: [project], next_cursor: null },
      },
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/projects/${project.id}`]: {
        status: 200,
        body: project,
      },
    });

    const { router } = await renderRoute("/");
    fireEvent.click(await screen.findByText("پروژه باز"));

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/p/p-open");
    });
    expect(haptic.tap).toHaveBeenCalled();
  });

  it("temporary_row_does_not_open_or_prefetch", async () => {
    const temp = makeProject({ id: "temp-1", title: "پروژه موقت" });
    const stub = stubFetch({
      [PROJECTS_URL]: {
        status: 200,
        body: { items: [temp], next_cursor: null },
      },
    });

    const { router } = await renderRoute("/");
    const row = await screen.findByText("پروژه موقت");
    fireEvent.pointerDown(row);
    fireEvent.click(row);

    expect(router.state.location.pathname).toBe("/");
    expect(stub.calls.some((call) => call.url.pathname.includes("/projects/temp-1"))).toBe(false);
  });

  it("main_button_new_project_for_member", async () => {
    stubFetch({
      [PROJECTS_URL]: {
        status: 200,
        body: { items: [], next_cursor: null },
      },
    });

    const { router } = await renderRoute("/", { role: "member" });
    await screen.findByText(fa.home.empty);

    const latest = mainButtonCalls[mainButtonCalls.length - 1];
    expect(latest?.text).toBe(fa.projects.new);
    act(() => {
      latest?.onClick();
    });

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/new/project");
    });
  });

  it("no_main_button_for_viewer", async () => {
    stubFetch({
      [PROJECTS_URL]: {
        status: 200,
        body: { items: [], next_cursor: null },
      },
    });

    await renderRoute("/", { role: "viewer" });
    await screen.findByText(fa.home.empty);

    expect(mainButtonCalls).toHaveLength(0);
  });
});
