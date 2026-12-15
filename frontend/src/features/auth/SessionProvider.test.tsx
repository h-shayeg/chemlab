import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createQueryClient } from "../../api/queryClient";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
import { stubFetch } from "../../test/fetchStub";
import { SessionProvider } from "./SessionProvider";

const mainButton = vi.hoisted(() => ({
  text: "",
  onClick: null as (() => void) | null,
}));

vi.mock("../../telegram/sdk", () => ({
  getInitData: () => "init-data-x",
}));

vi.mock("../../telegram/useMainButton", () => ({
  useMainButton: (text: string, onClick: () => void) => {
    mainButton.text = text;
    mainButton.onClick = onClick;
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

describe("session", () => {
  beforeEach(() => {
    clearToken();
    mainButton.text = "";
    mainButton.onClick = null;
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("shows_skeleton_while_signing_in", async () => {
    let finishSignIn: (() => void) | undefined;
    stubFetch({
      "POST /api/v1/auth/telegram": () =>
        new Promise((resolve) => {
          finishSignIn = () => resolve({ status: 200, body: okAuth });
        }),
    });

    const { container } = render(
      <QueryClientProvider client={createQueryClient()}>
        <SessionProvider>
          <div>ready</div>
        </SessionProvider>
      </QueryClientProvider>,
    );

    expect(container.querySelector('[aria-busy="true"]')).not.toBeNull();
    expect(screen.queryByText("ready")).toBeNull();

    await act(async () => {
      finishSignIn?.();
    });
  });

  it("shows_error_screen_when_sign_in_fails", async () => {
    stubFetch({
      "POST /api/v1/auth/telegram": {
        status: 500,
        body: { error: { code: "INTERNAL", message: "boom" } },
      },
    });

    render(
      <QueryClientProvider client={createQueryClient()}>
        <SessionProvider>
          <div>ready</div>
        </SessionProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText(fa.session.error)).toBeTruthy();
    expect(mainButton.text).toBe(fa.common.retry);
  });

  it("retry_button_signs_in_again", async () => {
    let attempts = 0;
    const stub = stubFetch({
      "POST /api/v1/auth/telegram": () => {
        attempts += 1;
        if (attempts === 1) {
          return { status: 500, body: { error: { code: "INTERNAL", message: "boom" } } };
        }
        return { status: 200, body: okAuth };
      },
    });

    render(
      <QueryClientProvider client={createQueryClient()}>
        <SessionProvider>
          <div>ready</div>
        </SessionProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText(fa.session.error)).toBeTruthy();

    act(() => {
      mainButton.onClick?.();
    });

    expect(await screen.findByText("ready")).toBeTruthy();
    expect(stub.calls).toHaveLength(2);
  });
});
