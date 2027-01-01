import {
  infiniteQueryOptions,
  queryOptions,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { RunIn, RunOut, RunPatch, RunRerunIn } from "../../api/types";

const PAGE_SIZE = 20;
const INITIAL_CURSOR: string | undefined = undefined;

export const runKeys = {
  all: (ws: string) => ["runs", ws] as const,
  list: (ws: string, sampleId: string) => ["runs", ws, "sample", sampleId] as const,
  detail: (ws: string, id: string) => ["runs", ws, "detail", id] as const,
  lineage: (ws: string, id: string) => ["runs", ws, "lineage", id] as const,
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

export function runLineageQuery(ws: string, id: string) {
  return queryOptions({
    queryKey: runKeys.lineage(ws, id),
    queryFn: async () =>
      unwrap(
        await api.GET("/w/{ws}/runs/{run_id}/lineage", {
          params: { path: { ws, run_id: id } },
        }),
      ),
  });
}

/** Stores a saved run and refreshes every other run query of the workspace. */
function useRunSaved(ws: string) {
  const queryClient = useQueryClient();
  return (saved: RunOut) => {
    queryClient.setQueryData(runKeys.detail(ws, saved.id), saved);
    void queryClient.invalidateQueries({
      queryKey: runKeys.all(ws),
      predicate: (query) => query.queryKey[2] !== "detail" || query.queryKey[3] !== saved.id,
    });
  };
}

export function useCreateRun(ws: string) {
  const onSuccess = useRunSaved(ws);
  return useMutation({
    mutationFn: async (body: RunIn) =>
      unwrap(await api.POST("/w/{ws}/runs", { params: { path: { ws } }, body })),
    onSuccess,
  });
}

export function useUpdateRun(ws: string, id: string) {
  const onSuccess = useRunSaved(ws);
  return useMutation({
    mutationFn: async (body: RunPatch) =>
      unwrap(
        await api.PATCH("/w/{ws}/runs/{run_id}", {
          params: { path: { ws, run_id: id } },
          body,
        }),
      ),
    onSuccess,
  });
}

export function useRerun(ws: string, parentId: string) {
  const onSuccess = useRunSaved(ws);
  return useMutation({
    mutationFn: async (body: RunRerunIn) =>
      unwrap(
        await api.POST("/w/{ws}/runs/{run_id}/rerun", {
          params: { path: { ws, run_id: parentId } },
          body,
        }),
      ),
    onSuccess,
  });
}

export function useDeleteRun(ws: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string): Promise<void> => {
      const res = await api.DELETE("/w/{ws}/runs/{run_id}", {
        params: { path: { ws, run_id: id } },
      });
      // A 204 has no body, so there is no data for `unwrap` to return.
      unwrap(res.response.status === 204 ? { ...res, data: null } : res);
    },
    onSuccess: (_data, id) => {
      const isDeleted = (key: readonly unknown[]) => key[3] === id;
      // The page of the deleted run is still mounted: mark it stale without asking for it again.
      void queryClient.invalidateQueries({
        queryKey: runKeys.all(ws),
        predicate: (query) => isDeleted(query.queryKey),
        refetchType: "none",
      });
      void queryClient.invalidateQueries({
        queryKey: runKeys.all(ws),
        predicate: (query) => !isDeleted(query.queryKey),
      });
    },
  });
}
