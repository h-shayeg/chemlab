import { cleanup, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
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

describe("project_page", () => {
  beforeEach(() => {
    clearToken();
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    clearToken();
    vi.unstubAllGlobals();
  });

  it("shows_archived_badge", async () => {
    stubFetch({
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/projects/p-arch`]: {
        status: 200,
        body: {
          id: "p-arch",
          title: "پروژه بایگانی",
          description: "توضیحات پروژه",
          status: "archived",
          created_by: "01950000-0000-7000-8000-000000000001",
          created_at: "2026-12-01T00:00:00Z",
          updated_at: "2026-12-01T00:00:00Z",
        },
      },
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/projects/p-arch/samples`]: {
        status: 200,
        body: { items: [], next_cursor: null },
      },
    });

    renderRoute("/p/p-arch");

    expect(await screen.findByText(fa.projects.archived)).toBeTruthy();
    expect(screen.getByText("پروژه بایگانی")).toBeTruthy();
    expect(await screen.findByText(fa.samples.empty)).toBeTruthy();
  });

  it("not_found_message_on_404", async () => {
    stubFetch({});

    renderRoute("/p/missing");

    expect(await screen.findByText(fa.projects.notFound)).toBeTruthy();
  });
});
