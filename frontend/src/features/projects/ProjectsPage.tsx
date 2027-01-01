import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { useNavigate } from "react-router";
import { loadFailed } from "../../api/errors";
import type { Role } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ListItem } from "../../components/ListItem";
import { LoadMore } from "../../components/LoadMore";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { canEdit } from "../../lib/roles";
import { haptic } from "../../telegram/haptics";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { ScanButton } from "../qr/ScanButton";
import { type ProjectStatus, projectListQuery, projectQuery } from "./api";

const HEADER_LINK = "rounded-lg px-2 py-1 text-sm font-medium text-accent active:opacity-70";

function NewProjectButton() {
  const navigate = useNavigate();
  const onClick = useCallback(() => {
    haptic.tap();
    void navigate("/new/project");
  }, [navigate]);
  useMainButton(fa.projects.new, onClick, { enabled: true, loading: false });
  return null;
}

export function ProjectsPage() {
  const { user, workspace } = useSession();
  const displayName = user.first_name || user.username || "";

  if (!workspace) {
    return (
      <main className="px-4 py-6 text-start">
        <p className="text-base text-text">{fa.home.greeting(displayName)}</p>
        <EmptyState message={fa.home.empty} />
      </main>
    );
  }

  return (
    <ProjectsList
      ws={workspace.id}
      workspaceName={workspace.name}
      isTeam={workspace.kind === "team"}
      displayName={displayName}
      isAdmin={user.is_platform_admin}
      role={workspace.role}
    />
  );
}

interface ProjectsListProps {
  ws: string;
  workspaceName: string;
  isTeam: boolean;
  displayName: string;
  isAdmin: boolean;
  role: Role;
}

function ProjectsList({
  ws,
  workspaceName,
  isTeam,
  displayName,
  isAdmin,
  role,
}: ProjectsListProps) {
  const { refreshWorkspaces } = useSession();
  const [status, setStatus] = useState<ProjectStatus>("active");
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const query = useInfiniteQuery(projectListQuery(ws, status));

  const items = query.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <main className="space-y-4 px-4 py-6 text-start">
      {canEdit(role) ? <NewProjectButton /> : null}

      <header>
        <div className="flex items-center justify-between gap-3">
          <h1 className="text-xl font-bold text-text">{fa.home.title}</h1>
          <div className="flex shrink-0 gap-1">
            <button
              type="button"
              onClick={() => {
                haptic.tap();
                void navigate("/search");
              }}
              className={HEADER_LINK}
            >
              {fa.search.title}
            </button>
            {canEdit(role) ? (
              <button
                type="button"
                onClick={() => {
                  haptic.tap();
                  void navigate("/inbox");
                }}
                className={HEADER_LINK}
              >
                {fa.inbox.title}
              </button>
            ) : null}
            <button
              type="button"
              onClick={() => {
                haptic.tap();
                void navigate("/invite");
              }}
              className={HEADER_LINK}
            >
              {fa.invite.title}
            </button>
          </div>
        </div>
        <p className="mt-1 text-base text-text">{fa.home.greeting(displayName)}</p>
        <div className="mt-2 flex items-center justify-between gap-3">
          <button
            type="button"
            aria-label={fa.team.switch(workspaceName)}
            onClick={() => {
              haptic.tap();
              void navigate("/workspaces");
            }}
            className="flex min-w-0 items-center gap-1 rounded-lg bg-secondary-bg px-3 py-1.5 text-sm font-medium text-text active:opacity-70"
          >
            <span className="truncate">{workspaceName}</span>
            <span aria-hidden className="text-hint">
              ▾
            </span>
          </button>
          {isAdmin ? (
            <button
              type="button"
              onClick={() => {
                haptic.tap();
                void navigate("/admin");
              }}
              className={`ms-auto shrink-0 ${HEADER_LINK}`}
            >
              {fa.admin.open}
            </button>
          ) : null}
          {isTeam ? (
            <button
              type="button"
              onClick={() => {
                haptic.tap();
                void navigate("/team");
              }}
              className={`shrink-0 ${HEADER_LINK}`}
            >
              {fa.team.members}
            </button>
          ) : null}
        </div>
        {role === "viewer" ? <p className="mt-2 text-xs text-hint">{fa.team.viewOnly}</p> : null}
      </header>

      <ScanButton />

      <div className="grid grid-cols-2 rounded-xl bg-secondary-bg p-1">
        {(
          [
            ["active", fa.projects.active],
            ["archived", fa.projects.archivedTab],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={status === value}
            onClick={() => {
              if (status !== value) {
                haptic.tap();
                setStatus(value);
              }
            }}
            className={`rounded-lg py-1.5 text-sm font-medium transition-colors ${
              status === value ? "bg-section-bg text-text shadow-xs" : "text-hint"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {query.isPending ? (
        <ScreenSkeleton />
      ) : loadFailed(query) ? (
        <ErrorScreen
          message={fa.session.error}
          actionText={fa.common.retry}
          onAction={() => {
            // Someone removed from a team falls back to a workspace they still have.
            refreshWorkspaces().catch(() => {});
            void query.refetch();
          }}
        />
      ) : items.length === 0 ? (
        <EmptyState message={fa.home.empty} />
      ) : (
        <div>
          <Section>
            {items.map((project) => {
              const isTemp = project.id.startsWith("temp-");
              return (
                <ListItem
                  key={project.id}
                  title={project.title}
                  subtitle={isTemp ? fa.common.saving : project.description}
                  disabled={isTemp}
                  onClick={
                    isTemp
                      ? undefined
                      : () => {
                          haptic.tap();
                          void navigate(`/p/${project.id}`);
                        }
                  }
                  onPrefetch={
                    isTemp
                      ? undefined
                      : () => {
                          void queryClient.prefetchQuery(projectQuery(ws, project.id));
                        }
                  }
                />
              );
            })}
          </Section>
          <LoadMore
            hasNextPage={query.hasNextPage}
            isLoading={query.isFetchingNextPage}
            onLoadMore={() => {
              void query.fetchNextPage();
            }}
          />
        </div>
      )}
    </main>
  );
}
