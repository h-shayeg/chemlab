import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { createQueryClient } from "../api/queryClient";
import { setToken } from "../api/token";
import type { Role } from "../api/types";
import { type Session, SessionContext } from "../features/auth/SessionProvider";
import { routes } from "../router";

export const TEST_WORKSPACE_ID = "01950000-0000-7000-8000-000000000002";

export function renderRoute(path: string, options: { role?: Role } = {}) {
  const { role = "owner" } = options;
  setToken("tok-test", 3600);
  const queryClient = createQueryClient();
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  const workspace = {
    id: TEST_WORKSPACE_ID,
    name: "آزمایشگاه شیمی",
    kind: "personal",
    role,
  };
  const session: Session = {
    user: {
      id: "01950000-0000-7000-8000-000000000001",
      telegram_id: 12345,
      username: "hadi",
      first_name: "Hadi",
      is_platform_admin: false,
    },
    workspaces: [workspace],
    workspace,
  };

  const result = render(
    <QueryClientProvider client={queryClient}>
      <SessionContext.Provider value={session}>
        <RouterProvider router={router} />
      </SessionContext.Provider>
    </QueryClientProvider>,
  );

  return { ...result, router, queryClient };
}
