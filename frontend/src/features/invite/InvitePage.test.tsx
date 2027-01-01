import { act, cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
import { WebApp } from "../../telegram/sdk";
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

const LINK = "https://t.me/TestLabBot?start=ref_abc123";
const INVITE_URL = "GET /api/v1/me/invite";

function stubInvite(count: number) {
  return stubFetch({
    [INVITE_URL]: { status: 200, body: { link: LINK, invited_count: count } },
  });
}

function stubClipboard(writeText: (text: string) => Promise<void>) {
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
}

describe("invite_page", () => {
  beforeEach(() => {
    clearToken();
    mainButton.calls.length = 0;
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    vi.unstubAllGlobals();
    Reflect.deleteProperty(navigator, "clipboard");
  });

  it("opens from the projects page", async () => {
    stubFetch({
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/projects`]: {
        status: 200,
        body: { items: [], next_cursor: null },
      },
      [INVITE_URL]: { status: 200, body: { link: LINK, invited_count: 0 } },
    });
    const { router } = await renderRoute("/", { role: "viewer" });

    fireEvent.click(screen.getByRole("button", { name: fa.invite.title }));

    expect(await screen.findByText(fa.invite.nobody)).toBeTruthy();
    expect(router.state.location.pathname).toBe("/invite");
  });

  it("shows the link without https and the count in Persian digits", async () => {
    stubInvite(3);
    await renderRoute("/invite");

    expect(await screen.findByText("t.me/TestLabBot?start=ref_abc123")).toBeTruthy();
    expect(screen.getByText("۳ نفر")).toBeTruthy();
    expect(screen.queryByText(fa.invite.nobody)).toBeNull();
  });

  it("copies the full link and resets the button after 2 s", async () => {
    stubInvite(0);
    const writeText = vi.fn(async (_: string) => {});
    stubClipboard(writeText);
    await renderRoute("/invite");
    const button = await screen.findByRole("button", { name: fa.invite.copy });

    vi.useFakeTimers();
    await act(async () => {
      fireEvent.click(button);
    });
    expect(writeText).toHaveBeenCalledWith(LINK);
    expect(button.textContent).toContain(fa.invite.copied);

    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(button.textContent).toBe(fa.invite.copy);
  });

  it.each(["refused", "missing"])("explains manual copy when the clipboard is %s", async (kind) => {
    stubInvite(0);
    if (kind === "refused") {
      stubClipboard(() => Promise.reject(new Error("denied")));
    }
    await renderRoute("/invite");

    fireEvent.click(await screen.findByRole("button", { name: fa.invite.copy }));

    expect((await screen.findByRole("alert")).textContent).toBe(fa.invite.copyFailed);
  });

  it("shares through Telegram with an encoded link and text", async () => {
    stubInvite(0);
    await renderRoute("/invite");
    await screen.findByText(fa.invite.nobody);

    const call = mainButton.calls.at(-1);
    expect(call?.text).toBe(fa.invite.send);
    act(() => call?.click());

    const [url] = vi.mocked(WebApp.openTelegramLink).mock.calls[0] ?? [""];
    expect(url.startsWith("https://t.me/share/url?url=https%3A%2F%2Ft.me%2F")).toBe(true);
    const parsed = new URL(url);
    expect(parsed.searchParams.get("url")).toBe(LINK);
    expect(parsed.searchParams.get("text")).toBe(fa.invite.message);
  });

  it("has no send button while loading", async () => {
    stubFetch({ [INVITE_URL]: () => new Promise(() => {}) });
    await renderRoute("/invite");

    expect(mainButton.calls).toHaveLength(0);
  });

  it("offers a retry when loading fails", async () => {
    stubFetch({
      [INVITE_URL]: { status: 503, body: { error: { code: "NOT_CONFIGURED", message: "x" } } },
    });
    await renderRoute("/invite");

    expect(await screen.findByText(fa.session.error, {}, { timeout: 5000 })).toBeTruthy();
    expect(mainButton.calls.at(-1)?.text).toBe(fa.common.retry);
  });
});
