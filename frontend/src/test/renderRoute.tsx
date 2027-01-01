import { QueryClientProvider } from "@tanstack/react-query";
import { act, render, waitFor } from "@testing-library/react";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { expect, vi } from "vitest";
import { createQueryClient } from "../api/queryClient";
import { setToken } from "../api/token";
import type { Role } from "../api/types";
import { type Session, SessionContext } from "../features/auth/SessionProvider";
import { createRoutes } from "../router";

export const TEST_WORKSPACE_ID = "01950000-0000-7000-8000-000000000002";

interface RenderOptions {
  role?: Role;
  kind?: "personal" | "team";
  admin?: boolean;
}

export async function renderRoute(path: string, options: RenderOptions = {}) {
  const { role = "owner", kind = "personal", admin = false } = options;
  setToken("tok-test", 3600);
  const queryClient = createQueryClient();
  const router = createMemoryRouter(createRoutes(), { initialEntries: [path] });
  const workspace = {
    id: TEST_WORKSPACE_ID,
    name: "آزمایشگاه شیمی",
    kind,
    role,
  };
  const session: Session = {
    user: {
      id: "01950000-0000-7000-8000-000000000001",
      telegram_id: 12345,
      username: "hadi",
      first_name: "Hadi",
      is_platform_admin: admin,
    },
    workspaces: [workspace],
    workspace,
    selectWorkspace: vi.fn(),
    refreshWorkspaces: vi.fn(async () => {}),
  };

  const result = render(
    <QueryClientProvider client={queryClient}>
      <SessionContext.Provider value={session}>
        <RouterProvider router={router} />
      </SessionContext.Provider>
    </QueryClientProvider>,
  );

  await waitFor(() => {
    expect(router.state.initialized).toBe(true);
  });

  await act(async () => {});

  const errors = router.state.errors;
  if (errors) {
    const values: unknown[] = Object.values(errors);
    if (values.length > 0) {
      const first = values[0];
      throw first instanceof Error ? first : new Error(JSON.stringify(first));
    }
  }

  return { ...result, router, queryClient, session };
}
