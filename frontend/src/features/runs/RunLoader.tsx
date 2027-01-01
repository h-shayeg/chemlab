import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useParams } from "react-router";
import { ApiError } from "../../api/errors";
import type { RunOut, SampleOut, TestTypeOut } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";
import { isFromLastVisit } from "../../lib/lastVisit";
import { useSession } from "../auth/hooks";
import { sampleQuery } from "../samples/api";
import { testTypesQuery } from "../testTypes/api";
import { runQuery } from "./api";

export interface RunData {
  ws: string;
  run: RunOut;
  sample: SampleOut;
  testTypes: TestTypeOut[];
}

interface RunLoaderProps {
  children: (data: RunData) => ReactNode;
}

function notFound() {
  return (
    <main className="px-4 py-6">
      <EmptyState message={fa.runs.notFound} />
    </main>
  );
}

/** Loads what the edit and rerun forms need before they can show their starting values. */
export function RunLoader({ children }: RunLoaderProps) {
  const { runId } = useParams();
  const { workspace } = useSession();

  if (!workspace || !runId) {
    return notFound();
  }

  return (
    <LoadedRun key={runId} ws={workspace.id} runId={runId}>
      {children}
    </LoadedRun>
  );
}

function LoadedRun({ ws, runId, children }: RunLoaderProps & { ws: string; runId: string }) {
  const runQ = useQuery(runQuery(ws, runId));
  const typesQ = useQuery(testTypesQuery());
  const sampleId = runQ.data?.sample_id ?? "";
  const sampleQ = useQuery({
    ...sampleQuery(ws, sampleId),
    enabled: sampleId.length > 0,
  });

  if (runQ.error instanceof ApiError && runQ.error.status === 404) {
    return notFound();
  }
  const outdated = isFromLastVisit(runQ);
  if (outdated && runQ.isFetching) {
    return <ScreenSkeleton />;
  }
  if (runQ.data && !outdated && sampleQ.data && typesQ.data) {
    return children({ ws, run: runQ.data, sample: sampleQ.data, testTypes: typesQ.data });
  }
  if (outdated || runQ.isError || sampleQ.isError || typesQ.isError) {
    return (
      <ErrorScreen
        message={fa.session.error}
        actionText={fa.common.retry}
        onAction={() => {
          void runQ.refetch();
          void typesQ.refetch();
          if (sampleId) {
            void sampleQ.refetch();
          }
        }}
      />
    );
  }
  return <ScreenSkeleton />;
}
