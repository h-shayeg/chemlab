import { infiniteQueryOptions, queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";

export const MIB = 1024 * 1024;

// Nothing here is kept on the device: see `shouldSave` in api/offlineCache.ts.
export function statsQuery() {
  return queryOptions({
    queryKey: ["admin", "stats"] as const,
    queryFn: async () => unwrap(await api.GET("/admin/stats")),
  });
}

export function userListQuery(q: string) {
  return infiniteQueryOptions({
    queryKey: ["admin", "users", q] as const,
    queryFn: async ({ pageParam }) =>
      unwrap(
        await api.GET("/admin/users", {
          params: { query: { q, ...(pageParam ? { cursor: pageParam } : {}) } },
        }),
      ),
    initialPageParam: "",
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  });
}

export function userQuery(userId: string) {
  return queryOptions({
    queryKey: ["admin", "user", userId] as const,
    queryFn: async () =>
      unwrap(await api.GET("/admin/users/{user_id}", { params: { path: { user_id: userId } } })),
  });
}

export function settingsQuery() {
  return queryOptions({
    queryKey: ["admin", "settings"] as const,
    queryFn: async () => unwrap(await api.GET("/admin/settings")),
    // A form is filled from this once, so it must not be an older copy.
    staleTime: 0,
    gcTime: 0,
  });
}
