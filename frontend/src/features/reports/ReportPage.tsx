import { useQuery } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { useParams } from "react-router";
import { ApiError } from "../../api/errors";
import type { ReportFormat, ReportScope, Role } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { Section } from "../../components/Section";
import { Segmented } from "../../components/Segmented";
import { fa } from "../../i18n/fa";
import { canDelete, canEdit } from "../../lib/roles";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { isUnfinished, reportsQuery, useCreateReport } from "./api";
import { ReportRow } from "./ReportRow";

const FORMATS: ReadonlyArray<{ value: ReportFormat; label: string }> = [
  { value: "pdf", label: fa.reports.formats.pdf },
  { value: "docx", label: fa.reports.formats.docx },
];

function isScope(value: string | undefined): value is ReportScope {
  return value === "project" || value === "sample" || value === "run";
}

export function ReportPage() {
  useBackButton();
  const { scope, scopeId } = useParams();
  const { user, workspace } = useSession();

  if (!workspace || !scopeId || !isScope(scope)) {
    return (
      <main className="px-4 py-6">
        <EmptyState message={fa.notFound.title} />
      </main>
    );
  }

  return (
    <Reports
      key={`${scope}:${scopeId}`}
      ws={workspace.id}
      role={workspace.role}
      userId={user.id}
      scope={scope}
      scopeId={scopeId}
    />
  );
}

interface ReportsProps {
  ws: string;
  role: Role;
  userId: string;
  scope: ReportScope;
  scopeId: string;
}

function Reports({ ws, role, userId, scope, scopeId }: ReportsProps) {
  const [format, setFormat] = useState<ReportFormat>("pdf");
  const query = useQuery(reportsQuery(ws, scope, scopeId));
  const create = useCreateReport(ws, scope, scopeId);
  const editable = canEdit(role);
  const reports = query.data ?? [];
  // An old failure is no use once something newer has been asked for.
  const shown = reports.filter((report, index) => index === 0 || report.status !== "failed");
  const making = create.isPending || reports.some((r) => r.format === format && isUnfinished(r));

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      <header className="space-y-2">
        <h1 className="text-xl font-bold text-text">{fa.reports.title}</h1>
        <p className="text-sm text-subtitle">{fa.reports.about[scope]}</p>
      </header>

      {editable ? (
        <>
          <Segmented
            label={fa.reports.format}
            options={FORMATS}
            value={format}
            onChange={setFormat}
          />
          <CreateButton
            loading={making}
            onCreate={() => {
              create.mutate(format, { onError: () => haptic.error() });
            }}
          />
        </>
      ) : null}
      {create.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {create.error instanceof ApiError && create.error.status === 429
            ? fa.reports.tooMany
            : fa.common.actionFailed}
        </p>
      ) : null}

      <Section title={fa.reports.listTitle}>
        {shown.map((report) => (
          <ReportRow
            key={report.id}
            ws={ws}
            scope={scope}
            scopeId={scopeId}
            report={report}
            deletable={editable && (report.created_by === userId || canDelete(role))}
          />
        ))}
        {query.isPending ? <p className="px-4 py-3 text-sm text-hint">…</p> : null}
        {query.isError ? (
          <div className="flex items-center justify-between gap-3 px-4 py-3">
            <p className="text-sm text-destructive">{fa.common.actionFailed}</p>
            <button
              type="button"
              onClick={() => {
                void query.refetch();
              }}
              className="rounded-lg py-1 text-sm font-medium text-accent active:opacity-70"
            >
              {fa.common.retry}
            </button>
          </div>
        ) : null}
        {query.isSuccess && shown.length === 0 ? (
          <p className="px-4 py-3 text-sm text-hint">{fa.reports.empty}</p>
        ) : null}
      </Section>
    </main>
  );
}

function CreateButton({ loading, onCreate }: { loading: boolean; onCreate: () => void }) {
  const onClick = useCallback(() => {
    haptic.tap();
    onCreate();
  }, [onCreate]);
  useMainButton(fa.reports.create, onClick, { enabled: !loading, loading });
  return null;
}
