import { queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { ReportFormat, ReportOut, ReportScope } from "../../api/types";

export const POLL_MS = 2000;

export const reportKey = (ws: string, scope: ReportScope, id: string) =>
  ["reports", ws, scope, id] as const;

export const isUnfinished = (report: ReportOut): boolean =>
  report.status === "queued" || report.status === "running";

export function reportsQuery(ws: string, scope: ReportScope, id: string) {
  return queryOptions({
    queryKey: reportKey(ws, scope, id),
    queryFn: async () =>
      unwrap(
        await api.GET("/w/{ws}/reports", {
          params: { path: { ws }, query: { scope_type: scope, scope_id: id } },
        }),
      ),
    // A report is made in the background, possibly while the app is closed.
    staleTime: 0,
    refetchInterval: (query) => (query.state.data?.some(isUnfinished) ? POLL_MS : false),
  });
}

export function useCreateReport(ws: string, scope: ReportScope, id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (format: ReportFormat) =>
      unwrap(
        await api.POST("/w/{ws}/reports", {
          params: { path: { ws } },
          body: { scope_type: scope, scope_id: id, format },
        }),
      ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: reportKey(ws, scope, id) }),
  });
}
