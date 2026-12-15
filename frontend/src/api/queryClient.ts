import { QueryCache, QueryClient } from "@tanstack/react-query";
import { ApiError } from "./errors";
import { clearToken } from "./token";

export function createQueryClient(): QueryClient {
  const queryClient: QueryClient = new QueryClient({
    queryCache: new QueryCache({
      onError(error) {
        if (!(error instanceof ApiError)) {
          return;
        }
        if (error.status === 401) {
          clearToken();
          void queryClient.invalidateQueries({ queryKey: ["session"] });
        } else if (error.code === "GATE_REQUIRED") {
          void queryClient.invalidateQueries({ queryKey: ["gate"] });
        }
      },
    }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry(failureCount, error) {
          if (error instanceof ApiError && error.status < 500) {
            return false;
          }
          return failureCount < 2;
        },
      },
    },
  });

  return queryClient;
}
