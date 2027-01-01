import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate, useParams } from "react-router";
import { z } from "zod";
import { ApiError, loadFailed } from "../../api/errors";
import type { ProjectOut, ProjectPatch, Role } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { Field } from "../../components/Field";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";
import { applyServerErrors } from "../../lib/forms";
import { isFromLastVisit } from "../../lib/lastVisit";
import { canDelete, canEdit } from "../../lib/roles";
import { confirm } from "../../telegram/confirm";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { projectQuery, useCreateProject, useDeleteProject, useUpdateProject } from "./api";

const projectSchema = z.object({
  title: z.string().trim().min(1, fa.projects.titleRequired).max(200),
  description: z.string().max(2000),
});

type ProjectFormValues = z.infer<typeof projectSchema>;

export function ProjectFormPage() {
  useBackButton();
  const { projectId } = useParams();
  const { workspace } = useSession();

  if (!workspace) {
    return <EmptyState message={fa.projects.notFound} />;
  }

  if (projectId) {
    return <EditProjectLoader ws={workspace.id} role={workspace.role} projectId={projectId} />;
  }

  return <ProjectForm ws={workspace.id} role={workspace.role} />;
}

interface EditProjectLoaderProps {
  ws: string;
  role: Role;
  projectId: string;
}

function EditProjectLoader({ ws, role, projectId }: EditProjectLoaderProps) {
  const query = useQuery(projectQuery(ws, projectId));

  const outdated = isFromLastVisit(query);
  if (query.isPending || (outdated && query.isFetching)) {
    return <ScreenSkeleton />;
  }

  if (!query.data || outdated || loadFailed(query)) {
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

  return <ProjectForm ws={ws} role={role} project={query.data} />;
}

interface ProjectFormProps {
  ws: string;
  role: Role;
  project?: ProjectOut | undefined;
}

function ProjectForm({ ws, role, project }: ProjectFormProps) {
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);
  const createProject = useCreateProject(ws);
  const updateProject = useUpdateProject(ws, project?.id ?? "");
  const deleteProject = useDeleteProject(ws);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isValid },
  } = useForm<ProjectFormValues>({
    resolver: zodResolver(projectSchema),
    mode: "onChange",
    defaultValues: {
      title: project?.title ?? "",
      description: project?.description ?? "",
    },
  });

  const isSaving = createProject.isPending || updateProject.isPending || deleteProject.isPending;

  const onSubmit = useCallback(
    async (values: ProjectFormValues) => {
      setFormError(null);
      const nextDescription = values.description === "" ? null : values.description;
      try {
        if (project) {
          const patch: ProjectPatch = {};
          if (values.title !== project.title) {
            patch.title = values.title;
          }
          if (nextDescription !== project.description) {
            patch.description = nextDescription;
          }
          if (Object.keys(patch).length > 0) {
            await updateProject.mutateAsync(patch);
          }
          haptic.success();
          void navigate(-1);
        } else {
          const created = await createProject.mutateAsync({
            title: values.title,
            description: nextDescription,
          });
          haptic.success();
          void navigate(`/p/${created.id}`, { replace: true });
        }
      } catch (error) {
        haptic.error();
        if (!applyServerErrors(error, setError)) {
          setFormError(fa.common.saveFailed);
        }
      }
    },
    [createProject, navigate, project, setError, updateProject],
  );

  const onSaveClick = useCallback(() => {
    void handleSubmit(onSubmit)();
  }, [handleSubmit, onSubmit]);

  useMainButton(fa.common.save, onSaveClick, {
    enabled: isValid && !isSaving,
    loading: isSaving,
  });

  async function onToggleArchive() {
    if (!project) {
      return;
    }
    const nextStatus = project.status === "active" ? "archived" : "active";
    if (nextStatus === "archived") {
      const ok = await confirm(fa.projects.confirmArchive);
      if (!ok) {
        return;
      }
    }
    setFormError(null);
    try {
      await updateProject.mutateAsync({ status: nextStatus });
      haptic.success();
      void navigate(-1);
    } catch {
      haptic.error();
      setFormError(fa.common.saveFailed);
    }
  }

  async function onDelete() {
    if (!project) {
      return;
    }
    const ok = await confirm(fa.projects.confirmDelete);
    if (!ok) {
      return;
    }
    setFormError(null);
    try {
      await deleteProject.mutateAsync(project.id);
      haptic.success();
      void navigate("/", { replace: true });
    } catch {
      haptic.error();
      setFormError(fa.common.saveFailed);
    }
  }

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      {formError ? (
        <p role="alert" className="rounded-xl bg-destructive/15 px-3 py-2 text-sm text-destructive">
          {formError}
        </p>
      ) : null}

      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void handleSubmit(onSubmit)();
        }}
        className="space-y-4"
      >
        <Field label={fa.projects.title} error={errors.title?.message} {...register("title")} />
        <Field
          label={fa.projects.description}
          error={errors.description?.message}
          multiline
          {...register("description")}
        />
      </form>

      {project ? (
        <div className="flex flex-col items-start gap-2 pt-2">
          {canEdit(role) ? (
            <button
              type="button"
              disabled={isSaving}
              onClick={() => {
                void onToggleArchive();
              }}
              className="py-1 text-sm font-medium text-accent active:opacity-70 disabled:opacity-50"
            >
              {project.status === "active" ? fa.projects.archive : fa.projects.unarchive}
            </button>
          ) : null}
          {canDelete(role) ? (
            <button
              type="button"
              disabled={isSaving}
              onClick={() => {
                void onDelete();
              }}
              className="py-1 text-sm font-medium text-destructive active:opacity-70 disabled:opacity-50"
            >
              {fa.projects.delete}
            </button>
          ) : null}
        </div>
      ) : null}
    </main>
  );
}
