import { useQuery } from "@tanstack/react-query";
import { useCallback } from "react";
import { useNavigate, useParams } from "react-router";
import { ApiError, loadFailed } from "../../api/errors";
import { Badge } from "../../components/Badge";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";
import { canEdit } from "../../lib/roles";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { ReportButton } from "../reports/ReportButton";
import { SampleList } from "../samples/SampleList";
import { projectQuery } from "./api";

export function ProjectPage() {
  useBackButton();
  const { projectId } = useParams();
  const { workspace } = useSession();

  if (!workspace || !projectId) {
    return <EmptyState message={fa.projects.notFound} />;
  }

  return (
    <ProjectDetail ws={workspace.id} projectId={projectId} editable={canEdit(workspace.role)} />
  );
}

function NewSampleButton({ projectId }: { projectId: string }) {
  const navigate = useNavigate();
  const onClick = useCallback(() => {
    haptic.tap();
    void navigate(`/p/${projectId}/new-sample`);
  }, [navigate, projectId]);
  useMainButton(fa.samples.new, onClick, { enabled: true, loading: false });
  return null;
}

interface ProjectDetailProps {
  ws: string;
  projectId: string;
  editable: boolean;
}

function ProjectDetail({ ws, projectId, editable }: ProjectDetailProps) {
  const navigate = useNavigate();
  const query = useQuery(projectQuery(ws, projectId));

  if (query.isPending) {
    return <ScreenSkeleton />;
  }

  if (!query.data || loadFailed(query)) {
    if (query.error instanceof ApiError && query.error.status === 404) {
      return (
        <main className="px-4 py-6">
          <EmptyState message={fa.projects.notFound} />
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

  const project = query.data;

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      {editable && project.status === "active" ? <NewSampleButton projectId={project.id} /> : null}

      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-2">
          <h1 className="text-xl font-bold text-text">{project.title}</h1>
          {project.status === "archived" ? (
            <Badge tone="warning">{fa.projects.archived}</Badge>
          ) : null}
        </div>
        <div className="flex shrink-0 gap-2">
          <ReportButton scope="project" scopeId={project.id} />
          {editable ? (
            <button
              type="button"
              onClick={() => {
                haptic.tap();
                void navigate(`/p/${project.id}/edit`);
              }}
              className="shrink-0 rounded-lg px-2 py-1 text-sm font-medium text-accent active:opacity-70"
            >
              {fa.common.edit}
            </button>
          ) : null}
        </div>
      </div>

      {project.description ? (
        <p className="whitespace-pre-wrap text-sm text-subtitle">{project.description}</p>
      ) : null}

      <SampleList ws={ws} projectId={project.id} />
    </main>
  );
}
