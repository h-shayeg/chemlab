import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, type ReactNode, useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import { isRefused, loadFailed, unwrap } from "../../api/errors";
import { signInOnce } from "../../api/token";
import type { UserOut, WorkspaceOut } from "../../api/types";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";

export interface Session {
  user: UserOut;
  workspaces: WorkspaceOut[];
  workspace: WorkspaceOut | undefined;
  /** Kept on the device, so the app reopens where it was left. */
  selectWorkspace: (id: string) => void;
  /** Reads the list again, after creating, joining or leaving a team. */
  refreshWorkspaces: () => Promise<void>;
}

const WORKSPACE_KEY = "chemlab-workspace";

// A webview may refuse storage; the app then just starts in the personal workspace.
function readWorkspaceId(): string | undefined {
  try {
    return window.localStorage.getItem(WORKSPACE_KEY) ?? undefined;
  } catch {
    return undefined;
  }
}

function saveWorkspaceId(id: string): void {
  try {
    window.localStorage.setItem(WORKSPACE_KEY, id);
  } catch {}
}

export const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const query = useQuery({
    queryKey: ["session"],
    // The access token stays in memory only: what this returns may be saved on the device.
    queryFn: async () => {
      const { user, workspaces } = await signInOnce();
      return { user, workspaces };
    },
    staleTime: Infinity,
    retry: false,
  });
  const [workspaceId, setWorkspaceId] = useState(readWorkspaceId);

  const queryClient = useQueryClient();
  const selectWorkspace = useCallback((id: string) => {
    saveWorkspaceId(id);
    setWorkspaceId(id);
  }, []);
  const refreshWorkspaces = useCallback(async () => {
    const { user, workspaces } = unwrap(await api.GET("/me"));
    queryClient.setQueryData(["session"], { user, workspaces });
  }, [queryClient]);
  const refused = query.isError && isRefused(query.error);

  useEffect(() => {
    // A blocked or unknown account keeps nothing from earlier visits.
    if (refused) {
      queryClient.removeQueries({ predicate: (item) => item.queryKey[0] !== "session" });
    }
  }, [refused, queryClient]);

  if (query.isPending) {
    return <ScreenSkeleton />;
  }

  if (!query.data || loadFailed(query)) {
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

  const value: Session = {
    user: query.data.user,
    workspaces: query.data.workspaces,
    workspace:
      query.data.workspaces.find((item) => item.id === workspaceId) ?? query.data.workspaces[0],
    selectWorkspace,
    refreshWorkspaces,
  };

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
