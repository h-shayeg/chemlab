import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router";
import { ApiError, loadFailed } from "../../api/errors";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { InfoRow } from "../../components/InfoRow";
import { ListItem } from "../../components/ListItem";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatDateTime } from "../../lib/format";
import { goBackOr } from "../../lib/nav";
import { canDelete, canEdit } from "../../lib/roles";
import { confirm } from "../../telegram/confirm";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useSession } from "../auth/hooks";
import { FilesSection } from "../files/FilesSection";
import { ReportButton } from "../reports/ReportButton";
import { sampleQuery } from "../samples/api";
import { useTestTypeMap } from "../testTypes/api";
import { runLineageQuery, runQuery, useDeleteRun } from "./api";
import { metadataRows } from "./metadata";
import { RunLineage } from "./RunLineage";
import { RunStatusBadge } from "./RunStatusBadge";

function isNotFound(error: unknown): boolean {
  return typeof error === "object" && error !== null && "status" in error && error.status === 404;
}

export function RunPage() {
  useBackButton();
  const { workspace } = useSession();
  const { runId = "" } = useParams();

  if (!workspace) {
    return null;
  }

  return (
    <RunDetail
      key={runId}
      ws={workspace.id}
      runId={runId}
      editable={canEdit(workspace.role)}
      deletable={canDelete(workspace.role)}
    />
  );
}

const TEXT_BUTTON =
  "shrink-0 rounded-lg px-2 py-1 text-sm font-medium text-accent active:opacity-70";

function RunDetail({
  ws,
  runId,
  editable,
  deletable,
}: {
  ws: string;
  runId: string;
  editable: boolean;
  deletable: boolean;
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const lineageQ = useQuery(runLineageQuery(ws, runId));
  const deleteRun = useDeleteRun(ws);
  const [deleteError, setDeleteError] = useState<"conflict" | "failed" | null>(null);
  const runQ = useQuery(runQuery(ws, runId));
  const { data: testTypes } = useTestTypeMap();
  const sampleId = runQ.data?.sample_id ?? "";
  const sampleQ = useQuery({
    ...sampleQuery(ws, sampleId),
    enabled: sampleId.length > 0,
  });

  if (runQ.isPending) {
    return <ScreenSkeleton />;
  }

  if (!runQ.data || loadFailed(runQ)) {
    if (isNotFound(runQ.error)) {
      return <EmptyState message={fa.runs.notFound} />;
    }
    return (
      <ErrorScreen
        message={fa.common.actionFailed}
        actionText={fa.common.retry}
        onAction={() => {
          void runQ.refetch();
        }}
      />
    );
  }

  const run = runQ.data;
  const testType = testTypes?.get(run.test_type_code);
  const rows = metadataRows(testType?.metadata_schema, run.metadata);
  const lineage = lineageQ.data ?? [];
  const hasReruns = lineage.some((other) => other.parent_run_id === run.id);

  async function handleDelete() {
    if (!(await confirm(fa.runs.confirmDelete))) {
      return;
    }
    setDeleteError(null);
    try {
      await deleteRun.mutateAsync(run.id);
      haptic.success();
      goBackOr(navigate, location, `/s/${run.sample_id}`);
    } catch (error) {
      haptic.error();
      if (error instanceof ApiError && error.status === 409) {
        setDeleteError("conflict");
        void lineageQ.refetch();
      } else {
        setDeleteError("failed");
      }
    }
  }

  function open(path: string, replace = false) {
    haptic.tap();
    void navigate(path, { replace });
  }

  return (
    <div className="space-y-4 px-4 pb-8">
      <div className="space-y-2 pt-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-xl font-bold text-text">
              {testType?.name_fa ?? run.test_type_code}
            </h1>
            <p className="mt-0.5 text-sm text-hint">
              <bdi dir="ltr">{run.test_type_code}</bdi>
            </p>
          </div>
          <RunStatusBadge status={run.status} />
        </div>
        <div className="flex gap-4">
          {editable ? (
            <>
              <button
                type="button"
                onClick={() => open(`/r/${run.id}/edit`)}
                className={TEXT_BUTTON}
              >
                {fa.common.edit}
              </button>
              <button
                type="button"
                onClick={() => open(`/r/${run.id}/repeat`)}
                className={TEXT_BUTTON}
              >
                {fa.runs.rerun.button}
              </button>
            </>
          ) : null}
          <ReportButton scope="run" scopeId={run.id} />
        </div>
      </div>

      <Section title={fa.runs.details}>
        <InfoRow label={fa.runs.runAt} value={formatDateTime(run.run_at)} />
        {run.attempt_no > 1 || lineage.length > 1 ? (
          <InfoRow label={fa.runs.attemptLabel} value={run.attempt_no.toLocaleString("fa-IR")} />
        ) : null}
        {run.instrument ? <InfoRow label={fa.runs.instrument} value={run.instrument} /> : null}
        {run.operator ? <InfoRow label={fa.runs.operator} value={run.operator} /> : null}
        <ListItem
          title={fa.runs.sample(sampleQ.data?.code ?? "…")}
          onClick={() => {
            haptic.tap();
            void navigate(`/s/${run.sample_id}`);
          }}
        />
      </Section>

      {lineage.length > 1 ? (
        // Replacing keeps Back from walking through old attempts, or into a deleted one.
        <RunLineage runs={lineage} currentId={run.id} onOpen={(id) => open(`/r/${id}`, true)} />
      ) : null}

      {rows.length > 0 ? (
        <Section title={fa.runs.metadata}>
          {rows.map((row) => (
            <InfoRow key={row.key} label={row.label} value={<bdi>{row.value}</bdi>} />
          ))}
        </Section>
      ) : null}

      {run.notes ? (
        <Section title={fa.samples.notes}>
          <p className="whitespace-pre-wrap px-4 py-3 text-sm text-text">{run.notes}</p>
        </Section>
      ) : null}

      <FilesSection ws={ws} target={{ runId: run.id }} testType={run.test_type_code} />

      {deletable ? (
        <div className="space-y-2 pt-2 text-center">
          {deleteError ? (
            <p role="alert" className="text-sm text-destructive">
              {deleteError === "conflict" ? fa.runs.hasReruns : fa.common.actionFailed}
            </p>
          ) : null}
          {hasReruns ? (
            deleteError === "conflict" ? null : (
              <p className="text-sm text-hint">{fa.runs.hasReruns}</p>
            )
          ) : (
            <button
              type="button"
              disabled={deleteRun.isPending}
              onClick={() => {
                void handleDelete();
              }}
              className="rounded-lg px-4 py-2 text-sm font-medium text-destructive active:opacity-70 disabled:opacity-50"
            >
              {fa.runs.delete}
            </button>
          )}
        </div>
      ) : null}
    </div>
  );
}
