import { infiniteQueryOptions, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { PresignIn } from "../../api/types";

const PAGE_SIZE = 20;
const INITIAL_CURSOR: string | undefined = undefined;

/** What a file is attached to. The API wants exactly one of the two. */
export type FileTarget = { sampleId: string } | { runId: string };

export const targetKey = (target: FileTarget): string =>
  "runId" in target ? `run:${target.runId}` : `sample:${target.sampleId}`;

export const fileKeys = {
  all: (ws: string) => ["files", ws] as const,
  list: (ws: string, target: FileTarget) => ["files", ws, targetKey(target)] as const,
};

export function filesQuery(ws: string, target: FileTarget) {
  const filter = "runId" in target ? { test_run_id: target.runId } : { sample_id: target.sampleId };
  return infiniteQueryOptions({
    queryKey: fileKeys.list(ws, target),
    initialPageParam: INITIAL_CURSOR,
    queryFn: async ({ pageParam }) =>
      unwrap(
        await api.GET("/w/{ws}/files", {
          params: {
            path: { ws },
            query:
              pageParam !== undefined
                ? { ...filter, limit: PAGE_SIZE, cursor: pageParam }
                : { ...filter, limit: PAGE_SIZE },
          },
        }),
      ),
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

/** Files sent to the bot that are not attached to anything yet. */
export function inboxQuery(ws: string) {
  return infiniteQueryOptions({
    // Under `all`, so that deleting or attaching a file refreshes it too.
    queryKey: [...fileKeys.all(ws), "inbox"] as const,
    initialPageParam: INITIAL_CURSOR,
    queryFn: async ({ pageParam }) =>
      unwrap(
        await api.GET("/w/{ws}/inbox", {
          params: {
            path: { ws },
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

export function useAssignFile(ws: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ fileId, target }: { fileId: string; target: FileTarget }) =>
      unwrap(
        await api.POST("/w/{ws}/files/{file_id}/assign", {
          params: { path: { ws, file_id: fileId } },
          body: "runId" in target ? { test_run_id: target.runId } : { sample_id: target.sampleId },
        }),
      ),
    // Also after a refusal: the file may have been attached or deleted elsewhere.
    onSettled: () => queryClient.invalidateQueries({ queryKey: fileKeys.all(ws) }),
  });
}

export async function presignFile(ws: string, body: PresignIn) {
  return unwrap(await api.POST("/w/{ws}/files/presign", { params: { path: { ws } }, body }));
}

export async function confirmFile(ws: string, fileId: string) {
  return unwrap(
    await api.POST("/w/{ws}/files/{file_id}/confirm", {
      params: { path: { ws, file_id: fileId } },
    }),
  );
}

export async function downloadLink(ws: string, fileId: string) {
  return unwrap(
    await api.GET("/w/{ws}/files/{file_id}/download", {
      params: { path: { ws, file_id: fileId } },
    }),
  );
}

export async function deleteFile(ws: string, fileId: string): Promise<void> {
  const res = await api.DELETE("/w/{ws}/files/{file_id}", {
    params: { path: { ws, file_id: fileId } },
  });
  // A 204 has no body, so there is no data for `unwrap` to return.
  unwrap(res.response.status === 204 ? { ...res, data: null } : res);
}

export function useDeleteFile(ws: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (fileId: string) => deleteFile(ws, fileId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: fileKeys.all(ws) }),
  });
}
