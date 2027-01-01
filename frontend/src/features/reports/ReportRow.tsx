import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { ReportOut, ReportScope } from "../../api/types";
import { fa } from "../../i18n/fa";
import { formatDateTime } from "../../lib/format";
import { confirm } from "../../telegram/confirm";
import { downloadFile } from "../../telegram/download";
import { haptic } from "../../telegram/haptics";
import { downloadLink, useDeleteFile } from "../files/api";
import { reportKey } from "./api";

const ACTION = "rounded-lg py-1 text-sm font-medium active:opacity-70 disabled:opacity-50";

interface ReportRowProps {
  ws: string;
  scope: ReportScope;
  scopeId: string;
  report: ReportOut;
  deletable: boolean;
}

export function ReportRow({ ws, scope, scopeId, report, deletable }: ReportRowProps) {
  const queryClient = useQueryClient();
  const remove = useDeleteFile(ws);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const name = `${fa.reports.formats[report.format]} · ${formatDateTime(report.created_at)}`;
  const fileId = report.status === "done" ? report.file_id : null;

  async function handleDownload(id: string) {
    haptic.tap();
    setError(false);
    setBusy(true);
    try {
      // A fresh link each time: they expire after a few minutes.
      const { url } = await downloadLink(ws, id);
      downloadFile(url, `${fa.reports.title}.${report.format}`);
    } catch {
      haptic.error();
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(id: string) {
    if (!(await confirm(fa.reports.confirmDelete))) {
      return;
    }
    setError(false);
    try {
      await remove.mutateAsync(id);
      haptic.success();
      await queryClient.invalidateQueries({ queryKey: reportKey(ws, scope, scopeId) });
    } catch {
      haptic.error();
      setError(true);
    }
  }

  return (
    <div className="space-y-1.5 border-b border-secondary-bg px-4 py-3 last:border-b-0">
      <p className="text-base font-medium text-text">{name}</p>
      {report.status === "failed" ? (
        <p className="text-sm text-destructive">{failureText(report.error)}</p>
      ) : null}
      {report.status === "queued" || report.status === "running" ? (
        <p role="status" className="text-sm text-hint">
          {fa.reports.making}
        </p>
      ) : null}
      {fileId ? (
        <div className="flex gap-5">
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              void handleDownload(fileId);
            }}
            className={`${ACTION} text-accent`}
          >
            {fa.files.download}
          </button>
          {deletable ? (
            <button
              type="button"
              disabled={remove.isPending}
              onClick={() => {
                void handleDelete(fileId);
              }}
              className={`${ACTION} text-destructive`}
            >
              {fa.files.delete}
            </button>
          ) : null}
        </div>
      ) : null}
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {fa.common.actionFailed}
        </p>
      ) : null}
    </div>
  );
}

function failureText(code: string | null): string {
  switch (code) {
    case "too_large":
      return fa.reports.failure.too_large;
    case "storage_full":
      return fa.reports.failure.storage_full;
    case "not_found":
      return fa.reports.failure.not_found;
    default:
      return fa.reports.failure.other;
  }
}
