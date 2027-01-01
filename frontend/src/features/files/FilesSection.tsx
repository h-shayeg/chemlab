import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useState, useSyncExternalStore } from "react";
import type { FileOut } from "../../api/types";
import { LoadMore } from "../../components/LoadMore";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatBytes, formatDateTime } from "../../lib/format";
import { canDelete, canEdit } from "../../lib/roles";
import { confirm } from "../../telegram/confirm";
import { downloadFile } from "../../telegram/download";
import { haptic } from "../../telegram/haptics";
import { useSession } from "../auth/hooks";
import { isDrawable } from "../preview/api";
import { PreviewPanel } from "../preview/PreviewPanel";
import {
  downloadLink,
  type FileTarget,
  fileKeys,
  filesQuery,
  targetKey,
  useDeleteFile,
} from "./api";
import {
  addUploads,
  cancelUpload,
  getUploads,
  retryUpload,
  subscribe,
  type UploadItem,
} from "./uploadStore";

const ROW = "space-y-1.5 border-b border-secondary-bg px-4 py-3 last:border-b-0";
const ACTION = "rounded-lg py-1 text-sm font-medium active:opacity-70 disabled:opacity-50";

export function FilesSection({
  ws,
  target,
  testType,
}: {
  ws: string;
  target: FileTarget;
  /** The run's test type, on a run's own page: its instrument files can be drawn there. */
  testType?: string;
}) {
  const { user, workspace } = useSession();
  const queryClient = useQueryClient();
  const query = useInfiniteQuery(filesQuery(ws, target));
  const key = targetKey(target);
  const uploads = useSyncExternalStore(subscribe, getUploads).filter(
    (item) => item.ws === ws && item.target === key,
  );
  const editable = canEdit(workspace?.role);
  const files = query.data?.pages.flatMap((page) => page.items) ?? [];

  function add(list: FileList | null) {
    if (!list || list.length === 0) {
      return;
    }
    haptic.tap();
    addUploads(ws, target, Array.from(list), () =>
      queryClient.invalidateQueries({ queryKey: fileKeys.all(ws) }),
    );
  }

  return (
    <div className="space-y-2">
      <Section title={fa.files.title}>
        {uploads.map((item) => (
          <UploadRow key={item.id} item={item} />
        ))}
        {files.map((file) => {
          const Row = testType && isDrawable(testType, file.original_name) ? ChartFileRow : FileRow;
          return (
            <Row
              key={file.id}
              ws={ws}
              file={file}
              fromRun={!("runId" in target) && file.test_run_id !== null}
              deletable={editable && (file.uploaded_by === user.id || canDelete(workspace?.role))}
            />
          );
        })}
        {query.isPending ? <p className="px-4 py-3 text-sm text-hint">…</p> : null}
        {query.isError ? (
          <div className="flex items-center justify-between gap-3 px-4 py-3">
            <p className="text-sm text-destructive">{fa.common.actionFailed}</p>
            <button
              type="button"
              onClick={() => {
                void query.refetch();
              }}
              className={`${ACTION} text-accent`}
            >
              {fa.common.retry}
            </button>
          </div>
        ) : null}
        {query.isSuccess && files.length === 0 && uploads.length === 0 ? (
          <p className="px-4 py-3 text-sm text-hint">{fa.files.empty}</p>
        ) : null}
      </Section>
      <LoadMore
        hasNextPage={query.hasNextPage}
        isLoading={query.isFetchingNextPage}
        onLoadMore={() => {
          void query.fetchNextPage();
        }}
      />
      {uploads.some((item) => item.phase !== "failed") ? (
        <p className="px-1 text-xs text-hint">{fa.files.keepOpen}</p>
      ) : null}
      {editable ? (
        <label className="block cursor-pointer rounded-xl bg-section-bg px-4 py-3 text-center text-sm font-medium text-accent active:opacity-70">
          {fa.files.add}
          <input
            type="file"
            multiple
            className="sr-only"
            onChange={(event) => {
              add(event.target.files);
              // So that picking the same file again still fires a change.
              event.target.value = "";
            }}
          />
        </label>
      ) : null}
    </div>
  );
}

function statusText(item: UploadItem): string {
  switch (item.phase) {
    case "uploading": {
      const ratio = item.size > 0 ? item.sent / item.size : 0;
      return fa.files.uploading(
        ratio.toLocaleString("fa-IR", { style: "percent", maximumFractionDigits: 0 }),
      );
    }
    case "failed":
      return fa.files.failure[item.failure ?? "other"];
    default:
      return fa.files[item.phase];
  }
}

function UploadRow({ item }: { item: UploadItem }) {
  const failed = item.phase === "failed";
  const canRetry = failed && item.failure !== "empty" && item.failure !== "tooLarge";

  return (
    <div className={ROW}>
      <p className="truncate text-base font-medium text-text">
        <bdi>{item.name}</bdi>
      </p>
      {failed ? null : (
        <progress
          aria-label={item.name}
          max={item.size}
          value={item.sent}
          className="h-1.5 w-full overflow-hidden rounded-full [&::-moz-progress-bar]:bg-accent [&::-webkit-progress-bar]:bg-secondary-bg [&::-webkit-progress-value]:bg-accent"
        />
      )}
      <p
        role={failed ? "alert" : undefined}
        className={`text-sm ${failed ? "text-destructive" : "text-hint"}`}
      >
        {statusText(item)}
      </p>
      <div className="flex gap-5">
        {canRetry ? (
          <button
            type="button"
            onClick={() => retryUpload(item.id)}
            className={`${ACTION} text-accent`}
          >
            {fa.common.retry}
          </button>
        ) : null}
        <button
          type="button"
          onClick={() => cancelUpload(item.id)}
          className={`${ACTION} text-hint`}
        >
          {failed ? fa.files.dismiss : fa.files.cancel}
        </button>
      </div>
    </div>
  );
}

/** Gone when it cannot load: offline, or a link kept from an earlier visit has expired. */
function Thumbnail({ url }: { url: string }) {
  const [broken, setBroken] = useState(false);
  if (broken) {
    return null;
  }
  return (
    <img
      src={url}
      // The name is written next to it.
      alt=""
      loading="lazy"
      onError={() => setBroken(true)}
      className="h-14 w-14 shrink-0 rounded-lg bg-secondary-bg object-cover"
    />
  );
}

/** The chart is asked for only when opened: building it is work for the server. */
function ChartFileRow(props: Omit<Parameters<typeof FileRow>[0], "action" | "children">) {
  const [open, setOpen] = useState(false);
  return (
    <FileRow
      {...props}
      action={
        <button
          type="button"
          aria-expanded={open}
          onClick={() => {
            haptic.tap();
            setOpen(!open);
          }}
          className={`${ACTION} text-accent`}
        >
          {open ? fa.preview.hide : fa.preview.show}
        </button>
      }
    >
      {open ? (
        <PreviewPanel ws={props.ws} fileId={props.file.id} name={props.file.original_name} />
      ) : null}
    </FileRow>
  );
}

export function FileRow({
  ws,
  file,
  fromRun,
  deletable,
  action,
  children,
}: {
  ws: string;
  file: FileOut;
  fromRun: boolean;
  deletable: boolean;
  /** One more button before the download button. */
  action?: ReactNode;
  children?: ReactNode;
}) {
  const remove = useDeleteFile(ws);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const details = [formatBytes(file.size_bytes), formatDateTime(file.created_at)];
  if (fromRun) {
    details.push(fa.files.runFile);
  }

  async function handleDownload() {
    haptic.tap();
    setError(false);
    setBusy(true);
    try {
      const { url } = await downloadLink(ws, file.id);
      downloadFile(url, file.original_name);
    } catch {
      haptic.error();
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete() {
    if (!(await confirm(fa.files.confirmDelete))) {
      return;
    }
    setError(false);
    try {
      await remove.mutateAsync(file.id);
      haptic.success();
    } catch {
      haptic.error();
      setError(true);
    }
  }

  return (
    <div className={ROW}>
      <div className="flex items-center gap-3">
        {file.thumbnail_url ? (
          <Thumbnail key={file.thumbnail_url} url={file.thumbnail_url} />
        ) : null}
        <div className="min-w-0 flex-1 space-y-1.5">
          <p className="truncate text-base font-medium text-text">
            <bdi>{file.original_name}</bdi>
          </p>
          <p className="text-sm text-hint">{details.join(" · ")}</p>
        </div>
      </div>
      {file.caption ? (
        <p dir="auto" className="line-clamp-4 whitespace-pre-wrap break-words text-sm text-text">
          {file.caption}
        </p>
      ) : null}
      <div className="flex gap-5">
        {action}
        <button
          type="button"
          disabled={busy}
          onClick={() => {
            void handleDownload();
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
              void handleDelete();
            }}
            className={`${ACTION} text-destructive`}
          >
            {fa.files.delete}
          </button>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {fa.common.actionFailed}
        </p>
      ) : null}
      {children}
    </div>
  );
}
