import {
  infiniteQueryOptions,
  queryOptions,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { RunIn } from "../../api/types";

const PAGE_SIZE = 20;
const INITIAL_CURSOR: string | undefined = undefined;

export const runKeys = {
  all: (ws: string) => ["runs", ws] as const,
  list: (ws: string, sampleId: string) => ["runs", ws, "sample", sampleId] as const,
  detail: (ws: string, id: string) => ["runs", ws, "detail", id] as const,
};

export function sampleRunsQuery(ws: string, sampleId: string) {
  return infiniteQueryOptions({
    queryKey: runKeys.list(ws, sampleId),
    initialPageParam: INITIAL_CURSOR,
    queryFn: async ({ pageParam }) =>
      unwrap(
        await api.GET("/w/{ws}/samples/{sample_id}/runs", {
          params: {
            path: { ws, sample_id: sampleId },
            query:
              pageParam !== undefined
                ? { limit: PAGE_SIZE, cursor: pageParam }
                : { limit: PAGE_SIZE },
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
        await api.GET("/w/{ws}/runs/{run_id}", {
          params: { path: { ws, run_id: id } },
        }),
      ),
  });
}

export function useCreateRun(ws: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: RunIn) =>
      unwrap(await api.POST("/w/{ws}/runs", { params: { path: { ws } }, body })),
    onSuccess: (created) => {
      queryClient.setQueryData(runKeys.detail(ws, created.id), created);
      void queryClient.invalidateQueries({
        queryKey: runKeys.all(ws),
        predicate: (query) => query.queryKey[3] !== created.id,
      });
    },
  });
}
