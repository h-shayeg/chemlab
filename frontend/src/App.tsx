import { QueryClientProvider } from "@tanstack/react-query";
import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { type ReactNode, useState } from "react";
import { RouterProvider } from "react-router/dom";
import { offlineCache } from "./api/offlineCache";
import { createQueryClient } from "./api/queryClient";
import { OfflineNotice } from "./components/OfflineNotice";
import { SessionProvider } from "./features/auth/SessionProvider";
import { GateGuard } from "./features/gate/GateGuard";
import { OutsideTelegram } from "./features/outside/OutsideTelegram";
import { markRestored } from "./lib/lastVisit";
import { router } from "./router";
import { getInitData, isInsideTelegram } from "./telegram/sdk";

const queryClient = createQueryClient();

function CacheProvider({ children }: { children: ReactNode }) {
  const [cache] = useState(() => offlineCache(getInitData()));

  if (!cache) {
    return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
  }
  return (
    <PersistQueryClientProvider
      client={queryClient}
      persistOptions={cache}
      // Restored data is shown at once and refreshed behind it.
      onSuccess={() => {
        markRestored(queryClient);
        void queryClient.invalidateQueries();
      }}
    >
      {children}
    </PersistQueryClientProvider>
  );
}

export function App() {
  if (!isInsideTelegram()) {
    return <OutsideTelegram />;
  }
  return (
    <CacheProvider>
      <OfflineNotice />
      <SessionProvider>
        <GateGuard>
          <RouterProvider router={router} />
        </GateGuard>
      </SessionProvider>
    </CacheProvider>
  );
}
