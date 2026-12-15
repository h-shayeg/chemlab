import { useQuery } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { InfoRow } from "../../components/InfoRow";
import { ListItem } from "../../components/ListItem";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatDateTime } from "../../lib/format";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useSession } from "../auth/hooks";
import { sampleQuery } from "../samples/api";
import { useTestTypeMap } from "../testTypes/api";
import { runQuery } from "./api";
import { metadataRows } from "./metadata";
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

  return <RunDetail ws={workspace.id} runId={runId} />;
}

function RunDetail({ ws, runId }: { ws: string; runId: string }) {
  const navigate = useNavigate();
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

  if (runQ.isError) {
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
  const parentRunId = run.parent_run_id;

  return (
    <div className="space-y-4 pb-8">
      <div className="flex items-start justify-between gap-3 px-4 pt-4">
        <div className="min-w-0">
          <h1 className="text-xl font-bold text-text">{testType?.name_fa ?? run.test_type_code}</h1>
          <p className="mt-0.5 text-sm text-hint">
            <bdi dir="ltr">{run.test_type_code}</bdi>
          </p>
        </div>
        <RunStatusBadge status={run.status} />
      </div>

      <Section title={fa.runs.details}>
        <InfoRow label={fa.runs.runAt} value={formatDateTime(run.run_at)} />
        {run.attempt_no > 1 ? (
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
        {parentRunId ? (
          <ListItem
            title={fa.runs.repeatOf}
            onClick={() => {
              haptic.tap();
              void navigate(`/r/${parentRunId}`);
            }}
          />
        ) : null}
      </Section>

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
    </div>
  );
}
