import { infiniteQueryOptions } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { SearchParams } from "./filters";

const PAGE_SIZE = 20;
const INITIAL_CURSOR: string | undefined = undefined;

export function searchQuery(ws: string, params: SearchParams) {
  return infiniteQueryOptions({
    queryKey: ["search", ws, params] as const,
    initialPageParam: INITIAL_CURSOR,
    queryFn: async ({ pageParam }) =>
      unwrap(
        await api.GET("/w/{ws}/search", {
          params: {
            path: { ws },
            query:
              pageParam !== undefined
                ? { ...params, limit: PAGE_SIZE, cursor: pageParam }
                : { ...params, limit: PAGE_SIZE },
          },
        }),
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    // Samples change elsewhere in the app, so a saved result is only a placeholder.
    staleTime: 0,
    gcTime: 5 * 60 * 1000,
  });
}
