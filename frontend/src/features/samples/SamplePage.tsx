import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router";
import { ApiError, loadFailed } from "../../api/errors";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ListItem } from "../../components/ListItem";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatDate } from "../../lib/format";
import { goBackOr } from "../../lib/nav";
import { canDelete, canEdit } from "../../lib/roles";
import { confirm } from "../../telegram/confirm";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useSession } from "../auth/hooks";
import { FilesSection } from "../files/FilesSection";
import { QrSection } from "../qr/QrSection";
import { ReportButton } from "../reports/ReportButton";
import { NewRunButton } from "../runs/NewRunButton";
import { RunList } from "../runs/RunList";
import { sampleQuery, useDeleteSample } from "./api";
import { SampleStatusBadge } from "./SampleStatusBadge";

const KNOWN_FIELDS = [
  ["temperature_c", fa.samples.cond.temperature_c],
  ["duration_min", fa.samples.cond.duration_min],
  ["solvent", fa.samples.cond.solvent],
  ["molar_ratio", fa.samples.cond.molar_ratio],
  ["atmosphere", fa.samples.cond.atmosphere],
  ["ph", fa.samples.cond.ph],
] as const;

const KNOWN_KEYS = new Set<string>([...KNOWN_FIELDS.map(([k]) => k), "reagents"]);

function isFilled(value: unknown): boolean {
  if (value === null || value === undefined || value === "") {
    return false;
  }
  return !Array.isArray(value) || value.length > 0;
}

function formatValue(value: unknown): string {
  return typeof value === "string" || typeof value === "number"
    ? String(value)
    : JSON.stringify(value);
}

function formatReagent(item: unknown): string | null {
  if (typeof item !== "object" || item === null) {
    return isFilled(item) ? formatValue(item) : null;
  }
  const map = new Map<string, unknown>(Object.entries(item) as Array<[string, unknown]>);
  const parts = (["name", "amount", "unit"] as const)
    .map((k) => map.get(k))
    .filter((v) => v !== null && v !== undefined && v !== "")
    .map(formatValue);
  return parts.length > 0 ? parts.join(" ") : null;
}

function extractConditions(raw: unknown) {
  if (typeof raw !== "object" || raw === null) {
    return null;
  }
  const entries = Object.entries(raw) as Array<[string, unknown]>;
  const byKey = new Map<string, unknown>(entries);

  const scalars = KNOWN_FIELDS.flatMap(([key, label]) => {
    const val = byKey.get(key);
    return isFilled(val) ? [{ key, label, value: formatValue(val) }] : [];
  });

  const reagents: Array<{ id: string; text: string }> = [];
  const rawReagents = byKey.get("reagents");
  if (Array.isArray(rawReagents)) {
    const seen = new Map<string, number>();
    for (const item of rawReagents) {
      const text = formatReagent(item);
      if (text !== null) {
        const count = (seen.get(text) ?? 0) + 1;
        seen.set(text, count);
        reagents.push({ id: `${text}#${count}`, text });
      }
    }
  }

  const extras = entries
    .filter(([key, val]) => !KNOWN_KEYS.has(key) && isFilled(val))
    .map(([key, val]) => ({ key, line: `${key}: ${formatValue(val)}` }));

  if (scalars.length === 0 && reagents.length === 0 && extras.length === 0) {
    return null;
  }
  return { scalars, reagents, extras };
}

export function SamplePage() {
  useBackButton();
  const { sampleId } = useParams();
  const { workspace } = useSession();

  if (!workspace || !sampleId) {
    return (
      <main className="px-4 py-6">
        <EmptyState message={fa.samples.notFound} />
      </main>
    );
  }

  return (
    <SampleDetail
      key={sampleId}
      ws={workspace.id}
      sampleId={sampleId}
      editable={canEdit(workspace.role)}
      deletable={canDelete(workspace.role)}
    />
  );
}

function ParentSampleRow({ ws, parentId }: { ws: string; parentId: string }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const parentQuery = useQuery(sampleQuery(ws, parentId));
  const code = parentQuery.data?.code ?? "…";

  return (
    <ListItem
      title={fa.samples.repeatOf(code)}
      onClick={() => {
        haptic.tap();
        void navigate(`/s/${parentId}`);
      }}
      onPrefetch={() => {
        void queryClient.prefetchQuery(sampleQuery(ws, parentId));
      }}
    />
  );
}

function SampleDetail({
  ws,
  sampleId,
  editable,
  deletable,
}: {
  ws: string;
  sampleId: string;
  editable: boolean;
  deletable: boolean;
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const query = useQuery(sampleQuery(ws, sampleId));
  const deleteSample = useDeleteSample(ws);
  const [deleteError, setDeleteError] = useState(false);

  if (query.isPending) {
    return <ScreenSkeleton />;
  }
  if (!query.data || loadFailed(query)) {
    if (query.error instanceof ApiError && query.error.status === 404) {
      return (
        <main className="px-4 py-6">
          <EmptyState message={fa.samples.notFound} />
        </main>
      );
    }
    return (
      <ErrorScreen
        message={fa.session.error}
        actionText={fa.common.retry}
        onAction={() => {
          void query.refetch();
        }}
      />
    );
  }

  const sample = query.data;
  const conditions = extractConditions(sample.conditions);

  async function handleDelete() {
    if (!(await confirm(fa.samples.confirmDelete))) {
      return;
    }
    setDeleteError(false);
    try {
      await deleteSample.mutateAsync(sample.id);
      haptic.success();
      goBackOr(navigate, location, `/p/${sample.project_id}`);
    } catch {
      haptic.error();
      setDeleteError(true);
    }
  }

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      <div className="space-y-2">
        <div className="flex items-start justify-between gap-3">
          <h1 className="min-w-0 break-all text-xl font-bold text-text">
            <bdi dir="ltr">{sample.code}</bdi>
          </h1>
          <SampleStatusBadge status={sample.status} />
        </div>
        <p className="text-base text-subtitle">{sample.material_name}</p>
        <div className="flex gap-4">
          {editable ? (
            <>
              <button
                type="button"
                onClick={() => {
                  haptic.tap();
                  void navigate(`/s/${sample.id}/edit`);
                }}
                className="shrink-0 rounded-lg px-2 py-1 text-sm font-medium text-accent active:opacity-70"
              >
                {fa.common.edit}
              </button>
              <button
                type="button"
                onClick={() => {
                  haptic.tap();
                  void navigate(`/s/${sample.id}/repeat`);
                }}
                className="shrink-0 rounded-lg px-2 py-1 text-sm font-medium text-accent active:opacity-70"
              >
                {fa.samples.repeat.button}
              </button>
            </>
          ) : null}
          <ReportButton scope="sample" scopeId={sample.id} />
        </div>
      </div>

      <Section title={fa.samples.details}>
        <div className="flex items-center justify-between gap-3 border-b border-secondary-bg px-4 py-3 last:border-b-0">
          <span className="text-sm text-subtitle">{fa.samples.synthesisDate}</span>
          <span className="text-sm font-medium text-text">{formatDate(sample.synthesis_date)}</span>
        </div>
        {sample.parent_sample_id ? (
          <ParentSampleRow ws={ws} parentId={sample.parent_sample_id} />
        ) : null}
      </Section>

      <QrSection ws={ws} sampleId={sample.id} code={sample.code} />

      {conditions ? (
        <Section title={fa.samples.conditions}>
          {conditions.scalars.map((row) => (
            <div
              key={row.key}
              className="flex items-center justify-between gap-3 border-b border-secondary-bg px-4 py-3 last:border-b-0"
            >
              <span className="text-sm text-subtitle">{row.label}</span>
              <span className="text-sm font-medium text-text">{row.value}</span>
            </div>
          ))}
          {conditions.reagents.length > 0 ? (
            <div className="space-y-1.5 border-b border-secondary-bg px-4 py-3 last:border-b-0">
              <div className="text-sm text-subtitle">{fa.samples.cond.reagents}</div>
              <ul className="space-y-1 text-sm font-medium text-text">
                {conditions.reagents.map((reagent) => (
                  <li key={reagent.id}>{reagent.text}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {conditions.extras.map((extra) => (
            <div
              key={extra.key}
              className="border-b border-secondary-bg px-4 py-3 text-sm text-text last:border-b-0"
            >
              {extra.line}
            </div>
          ))}
        </Section>
      ) : null}

      {sample.notes ? (
        <Section title={fa.samples.notes}>
          <p className="whitespace-pre-wrap px-4 py-3 text-sm text-text">{sample.notes}</p>
        </Section>
      ) : null}

      <RunList ws={ws} sampleId={sample.id} />
      {editable ? (
        <NewRunButton ws={ws} projectId={sample.project_id} sampleId={sample.id} />
      ) : null}

      <FilesSection ws={ws} target={{ sampleId: sample.id }} />

      {deletable ? (
        <div className="space-y-2 pt-2 text-center">
          {deleteError ? (
            <p role="alert" className="text-sm text-destructive">
              {fa.common.actionFailed}
            </p>
          ) : null}
          <button
            type="button"
            disabled={deleteSample.isPending}
            onClick={() => {
              void handleDelete();
            }}
            className="rounded-lg px-4 py-2 text-sm font-medium text-destructive active:opacity-70 disabled:opacity-50"
          >
            {fa.samples.delete}
          </button>
        </div>
      ) : null}
    </main>
  );
}
