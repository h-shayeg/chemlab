import {
  infiniteQueryOptions,
  queryOptions,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type {
  PageSampleOut,
  SampleIn,
  SampleOut,
  SamplePatch,
  SampleRepeatIn,
  SampleStatus,
} from "../../api/types";

export const sampleKeys = {
  all: (ws: string) => ["samples", ws] as const,
  list: (ws: string, projectId: string, status: SampleStatus | null) =>
    ["samples", ws, "list", projectId, status] as const,
  detail: (ws: string, id: string) => ["samples", ws, "detail", id] as const,
};

export function sampleListQuery(ws: string, projectId: string, status: SampleStatus | null) {
  return infiniteQueryOptions({
    queryKey: sampleKeys.list(ws, projectId, status),
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const query: { status?: SampleStatus; limit: number; cursor?: string } = { limit: 20 };
      if (status !== null) {
        query.status = status;
      }
      if (pageParam !== undefined) {
        query.cursor = pageParam;
      }
      const res = await api.GET("/w/{ws}/projects/{project_id}/samples", {
        params: { path: { ws, project_id: projectId }, query },
      });
      return unwrap(res);
    },
    getNextPageParam: (last: PageSampleOut) => last.next_cursor ?? undefined,
  });
}

export function sampleQuery(ws: string, id: string) {
  return queryOptions({
    queryKey: sampleKeys.detail(ws, id),
    queryFn: async () => {
      const res = await api.GET("/w/{ws}/samples/{sample_id}", {
        params: { path: { ws, sample_id: id } },
      });
      return unwrap(res);
    },
  });
}

export function useCreateSample(ws: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (body: SampleIn): Promise<SampleOut> => {
      const res = await api.POST("/w/{ws}/samples", {
        params: { path: { ws } },
        body,
      });
      return unwrap(res);
    },
    onSuccess: (created) => {
      queryClient.setQueryData(sampleKeys.detail(ws, created.id), created);
      void queryClient.invalidateQueries({
        queryKey: sampleKeys.all(ws),
        predicate: (query) => query.queryKey[2] !== "detail" || query.queryKey[3] !== created.id,
      });
    },
  });
}

export function useRepeatSample(ws: string, parentId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (body: SampleRepeatIn): Promise<SampleOut> => {
      const res = await api.POST("/w/{ws}/samples/{sample_id}/repeat", {
        params: { path: { ws, sample_id: parentId } },
        body,
      });
      return unwrap(res);
    },
    onSuccess: (created) => {
      queryClient.setQueryData(sampleKeys.detail(ws, created.id), created);
      void queryClient.invalidateQueries({
        queryKey: sampleKeys.all(ws),
        predicate: (query) => query.queryKey[2] !== "detail" || query.queryKey[3] !== created.id,
      });
    },
  });
}

export function useUpdateSample(ws: string, id: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (body: SamplePatch): Promise<SampleOut> => {
      const res = await api.PATCH("/w/{ws}/samples/{sample_id}", {
        params: { path: { ws, sample_id: id } },
        body,
      });
      return unwrap(res);
    },
    onSuccess: (updated) => {
      queryClient.setQueryData(sampleKeys.detail(ws, id), updated);
      void queryClient.invalidateQueries({
        queryKey: sampleKeys.all(ws),
        predicate: (query) => query.queryKey[2] !== "detail" || query.queryKey[3] !== id,
      });
    },
  });
}

export function useDeleteSample(ws: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (id: string): Promise<void> => {
      const res = await api.DELETE("/w/{ws}/samples/{sample_id}", {
        params: { path: { ws, sample_id: id } },
      });
      if (res.response.status === 204 && res.error === undefined) {
        unwrap({ ...res, data: null });
        return;
      }
      unwrap(res);
    },
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: sampleKeys.detail(ws, id), exact: true });
      void queryClient.invalidateQueries({ queryKey: sampleKeys.all(ws) });
    },
  });
}
