import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { PreviewOut } from "../../api/types";

export const POLL_MS = 2000;
/** About a minute: after that the server is not going to answer soon. */
export const MAX_POLLS = 30;

const TEXT = ["asc", "csv", "dat", "tsv", "txt", "xy"];

// Mirrors the parser registry in backend/app/modules/parsers/service.py.
const DRAWABLE: Record<string, readonly string[]> = {
  XRD: [...TEXT, "xye", "xrdml", "ras"],
  FTIR: [...TEXT, "dpt", "dx", "jcm", "jdx"],
};

export function isDrawable(testTypeCode: string, filename: string): boolean {
  const dot = filename.lastIndexOf(".");
  const extension = filename.slice(dot + 1).toLowerCase();
  return dot >= 0 && (DRAWABLE[testTypeCode]?.includes(extension) ?? false);
}

export const previewKey = (ws: string, fileId: string) => ["preview", ws, fileId] as const;

export function previewQuery(ws: string, fileId: string) {
  return queryOptions({
    queryKey: previewKey(ws, fileId),
    queryFn: async () =>
      unwrap(
        await api.GET("/w/{ws}/files/{file_id}/preview", {
          params: { path: { ws, file_id: fileId } },
        }),
      ),
    // A file never changes, so neither does its curve. Anything else is asked again.
    staleTime: (query) =>
      (query.state.data as PreviewOut | undefined)?.status === "ready" ? 60 * 60 * 1000 : 0,
    refetchInterval: (query) =>
      query.state.data?.status === "pending" && query.state.dataUpdateCount < MAX_POLLS
        ? POLL_MS
        : false,
  });
}
