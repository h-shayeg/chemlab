import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createQueryClient } from "../../api/queryClient";
import { clearToken } from "../../api/token";
import { stubFetch } from "../../test/fetchStub";
import { SessionProvider } from "../auth/SessionProvider";
import { HomePage } from "./HomePage";

vi.mock("../../telegram/sdk", () => ({
  getInitData: () => "init-data-x",
}));

vi.mock("../../telegram/useMainButton", () => ({
  useMainButton: vi.fn<() => void>(),
}));

describe("home", () => {
  beforeEach(() => {
    clearToken();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("greets_user_by_first_name", async () => {
    stubFetch({
      "POST /api/v1/auth/telegram": {
        status: 200,
        body: {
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
              name: "آزمایشگاه شیمی",
              kind: "personal",
              role: "owner",
            },
          ],
        },
      },
    });

    render(
      <QueryClientProvider client={createQueryClient()}>
        <SessionProvider>
          <HomePage />
        </SessionProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("سلام Hadi")).toBeTruthy();
    expect(screen.getByText("آزمایشگاه شیمی")).toBeTruthy();
  });
});
