import { useQuery, useQueryClient } from "@tanstack/react-query";
import { loadFailed } from "../../api/errors";
import { fa } from "../../i18n/fa";
import { MAX_POLLS, previewKey, previewQuery } from "./api";
import { SpectrumChart } from "./SpectrumChart";

export function PreviewPanel({ ws, fileId, name }: { ws: string; fileId: string; name: string }) {
  const queryClient = useQueryClient();
  const query = useQuery(previewQuery(ws, fileId));
  const preview = query.data;

  const retry = () => {
    // Also starts the count of polls over.
    void queryClient.resetQueries({ queryKey: previewKey(ws, fileId) });
  };

  if (preview?.status === "ready" && preview.data && !loadFailed(query)) {
    const { data } = preview;
    return (
      <div className="space-y-1">
        <SpectrumChart data={data} name={name} />
        {data.scans > 1 ? <p className="text-xs text-hint">{fa.preview.firstScan}</p> : null}
        {data.points_total > data.x.length ? (
          <p className="text-xs text-hint">{fa.preview.reduced(data.points_total)}</p>
        ) : null}
      </div>
    );
  }

  const gaveUp =
    preview?.status === "pending" &&
    (queryClient.getQueryState(previewKey(ws, fileId))?.dataUpdateCount ?? 0) >= MAX_POLLS;

  if (loadFailed(query) || gaveUp) {
    return (
      <div className="flex items-center justify-between gap-3">
        <p role="alert" className="text-sm text-destructive">
          {gaveUp ? fa.preview.slow : fa.common.actionFailed}
        </p>
        <button
          type="button"
          onClick={retry}
          className="shrink-0 rounded-lg py-1 text-sm font-medium text-accent active:opacity-70"
        >
          {fa.common.retry}
        </button>
      </div>
    );
  }

  if (preview?.status === "failed" || preview?.status === "unsupported") {
    return (
      <p role="alert" className="text-sm text-destructive">
        {fa.preview.failure[preview.error ?? "unreadable"]}
      </p>
    );
  }

  return <p className="text-sm text-hint">{fa.preview.making}</p>;
}
