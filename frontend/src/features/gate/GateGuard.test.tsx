import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createQueryClient } from "../../api/queryClient";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
import { createFakeWebApp, type FakeWebApp } from "../../test/fakeWebApp";
import { stubFetch } from "../../test/fetchStub";
import { GateGuard } from "./GateGuard";

let fakeWebApp: FakeWebApp;
let mainButtonHandler: (() => void) | null = null;

const hapticMock = vi.hoisted(() => ({
  tap: vi.fn<() => void>(),
  success: vi.fn<() => void>(),
  error: vi.fn<() => void>(),
}));

vi.mock("../../telegram/sdk", () => ({
  getInitData: () => "init-data-x",
  WebApp: {
    openTelegramLink: (url: string) => fakeWebApp.openTelegramLink(url),
  },
}));

vi.mock("../../telegram/haptics", () => ({
  haptic: hapticMock,
}));

vi.mock("../../telegram/useMainButton", () => ({
  useMainButton: (_text: string, onClick: () => void) => {
    mainButtonHandler = onClick;
  },
}));

const okAuth = {
  access_token: "tok-1",
  token_type: "bearer",
  expires_in: 3600,
  user: {
    id: "01950000-0000-7000-8000-000000000001",
    telegram_id: 12345,
    username: "hadi",
    first_name: "Hadi",
    is_platform_admin: false,
  },
  workspaces: [
    {
      id: "01950000-0000-7000-8000-000000000002",
      name: "Lab One",
      kind: "personal",
      role: "owner",
    },
  ],
};

const CHANNEL_URL = "https://t.me/chemlab_channel";

function renderGate() {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <GateGuard>
        <div>app-body</div>
      </GateGuard>
    </QueryClientProvider>,
  );
}

describe("gate", () => {
  beforeEach(() => {
    clearToken();
    fakeWebApp = createFakeWebApp();
    mainButtonHandler = null;
    hapticMock.tap.mockReset();
    hapticMock.success.mockReset();
    hapticMock.error.mockReset();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("member_sees_app", async () => {
    stubFetch({
      "POST /api/v1/auth/telegram": { status: 200, body: okAuth },
      "GET /api/v1/me/gate": { status: 200, body: { member: true, channel_url: CHANNEL_URL } },
    });

    renderGate();

    expect(await screen.findByText("app-body")).toBeTruthy();
  });

  it("non_member_sees_gate_page", async () => {
    stubFetch({
      "POST /api/v1/auth/telegram": { status: 200, body: okAuth },
      "GET /api/v1/me/gate": { status: 200, body: { member: false, channel_url: CHANNEL_URL } },
    });

    renderGate();

    expect(await screen.findByText(fa.gate.title)).toBeTruthy();
    expect(screen.getByText(fa.gate.body)).toBeTruthy();
    expect(screen.queryByText("app-body")).toBeNull();
  });

  it("open_channel_uses_openTelegramLink", async () => {
    stubFetch({
      "POST /api/v1/auth/telegram": { status: 200, body: okAuth },
      "GET /api/v1/me/gate": { status: 200, body: { member: false, channel_url: CHANNEL_URL } },
    });

    renderGate();

    const button = await screen.findByRole("button", { name: fa.gate.openChannel });
    fireEvent.click(button);

    expect(fakeWebApp.openTelegramLink).toHaveBeenCalledWith(CHANNEL_URL);
  });

  it("joined_rechecks_with_refresh_true", async () => {
    const stub = stubFetch({
      "POST /api/v1/auth/telegram": { status: 200, body: okAuth },
      "GET /api/v1/me/gate": (req) => ({
        status: 200,
        body: {
          member: req.url.searchParams.get("refresh") === "true",
          channel_url: CHANNEL_URL,
        },
      }),
    });

    renderGate();

    expect(await screen.findByText(fa.gate.title)).toBeTruthy();

    act(() => {
      mainButtonHandler?.();
    });

    expect(await screen.findByText("app-body")).toBeTruthy();
    const refreshCalls = stub.calls.filter(
      (call) =>
        call.url.pathname === "/api/v1/me/gate" && call.url.searchParams.get("refresh") === "true",
    );
    expect(refreshCalls).toHaveLength(1);
    expect(hapticMock.success).toHaveBeenCalledTimes(1);
  });

  it("still_not_member_shows_not_yet", async () => {
    stubFetch({
      "POST /api/v1/auth/telegram": { status: 200, body: okAuth },
      "GET /api/v1/me/gate": { status: 200, body: { member: false, channel_url: CHANNEL_URL } },
    });

    renderGate();

    expect(await screen.findByText(fa.gate.title)).toBeTruthy();

    act(() => {
      mainButtonHandler?.();
    });

    expect(await screen.findByText(fa.gate.notYet)).toBeTruthy();
    expect(hapticMock.error).toHaveBeenCalledTimes(1);
  });
});
