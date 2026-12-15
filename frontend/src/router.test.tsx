import { cleanup, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "./api/token";
import { fa } from "./i18n/fa";
import { routes } from "./router";
import { renderRoute } from "./test/renderRoute";

vi.mock("./telegram/useMainButton", () => ({
  useMainButton: vi.fn(),
}));

vi.mock("./telegram/useBackButton", () => ({
  useBackButton: vi.fn(),
}));

vi.mock("./telegram/haptics", () => ({
  haptic: {
    tap: vi.fn(),
    success: vi.fn(),
    error: vi.fn(),
  },
}));

vi.mock("./telegram/sdk", async () => {
  const { createFakeWebApp } = await import("./test/fakeWebApp");
  return { WebApp: createFakeWebApp() };
});

describe("router", () => {
  beforeEach(() => {
    clearToken();
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    clearToken();
    vi.unstubAllGlobals();
  });

  it("pages_except_list_and_not_found_are_lazy", () => {
    const root = routes[0];
    const children = root?.children ?? [];
    expect(children.length).toBeGreaterThan(0);

    for (const child of children) {
      if (child.path === "/" || child.path === "*") {
        expect(child.element).toBeDefined();
        expect(child.lazy).toBeUndefined();
      } else {
        expect(child.lazy).toBeDefined();
        expect(child.element).toBeUndefined();
      }
    }
  });

  it("unknown_path_shows_not_found", async () => {
    await renderRoute("/nope");

    expect(await screen.findByText(fa.notFound.title)).toBeTruthy();
  });
});
