import { useQuery } from "@tanstack/react-query";
import { createContext, type ReactNode, useState } from "react";
import { signIn } from "../../api/auth";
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
    queryFn: signIn,
    staleTime: Infinity,
    retry: false,
  });
  const [workspaceId, setWorkspaceId] = useState<string>();

  if (query.isPending) {
    return <ScreenSkeleton />;
  }

  if (query.isError) {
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
