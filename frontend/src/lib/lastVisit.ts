import type { QueryClient } from "@tanstack/react-query";

// The newest load time among restored queries. Anything up to it came from the device.
let restoredUpTo = 0;

export function markRestored(queryClient: QueryClient): void {
  restoredUpTo = Math.max(
    0,
    ...queryClient
      .getQueryCache()
      .getAll()
      .map((query) => query.state.dataUpdatedAt),
  );
}

/**
 * Whether data was loaded on an earlier visit and restored from the device. Forms save what they
 * started from, so they wait for a fresh copy instead of starting from such data.
 */
export function isFromLastVisit(query: { data: unknown; dataUpdatedAt: number }): boolean {
  return query.data !== undefined && query.dataUpdatedAt <= restoredUpTo;
}
