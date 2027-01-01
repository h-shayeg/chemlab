import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, type ReactNode, useEffect, useState } from "react";
import { isRefused, loadFailed } from "../../api/errors";
import { signInOnce } from "../../api/token";
import type { UserOut, WorkspaceOut } from "../../api/types";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";

export interface Session {
  user: UserOut;
  workspaces: WorkspaceOut[];
  workspace: WorkspaceOut | undefined;
  /** A scanned code may belong to another workspace the user is a member of. */
  selectWorkspace: (id: string) => void;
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
  const [workspaceId, setWorkspaceId] = useState<string>();

  const queryClient = useQueryClient();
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
    selectWorkspace: setWorkspaceId,
  };

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
