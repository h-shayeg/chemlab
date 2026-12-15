import { infiniteQueryOptions, queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";

const PAGE_SIZE = 20;

export const runKeys = {
  all: (ws: string) => ["runs", ws] as const,
  list: (ws: string, sampleId: string) => ["runs", ws, "sample", sampleId] as const,
  detail: (ws: string, id: string) => ["runs", ws, "detail", id] as const,
};

export function sampleRunsQuery(ws: string, sampleId: string) {
  return infiniteQueryOptions({
    queryKey: runKeys.list(ws, sampleId),
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) =>
      unwrap(
        await api.GET("/api/v1/w/{ws}/samples/{sample_id}/runs", {
          params: {
            path: { ws, sample_id: sampleId },
            query: { limit: PAGE_SIZE, cursor: pageParam },
          },
        }),
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function runQuery(ws: string, id: string) {
  return queryOptions({
    queryKey: runKeys.detail(ws, id),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/w/{ws}/runs/{run_id}", {
          params: { path: { ws, run_id: id } },
        }),
      ),
  });
}
