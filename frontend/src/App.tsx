import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "react-router/dom";
import { createQueryClient } from "./api/queryClient";
import { SessionProvider } from "./features/auth/SessionProvider";
import { GateGuard } from "./features/gate/GateGuard";
import { OutsideTelegram } from "./features/outside/OutsideTelegram";
import { router } from "./router";
import { isInsideTelegram } from "./telegram/sdk";

const queryClient = createQueryClient();

export function App() {
  if (!isInsideTelegram()) {
    return <OutsideTelegram />;
  }
  return (
    <QueryClientProvider client={queryClient}>
      <SessionProvider>
        <GateGuard>
          <RouterProvider router={router} />
        </GateGuard>
      </SessionProvider>
    </QueryClientProvider>
  );
}
