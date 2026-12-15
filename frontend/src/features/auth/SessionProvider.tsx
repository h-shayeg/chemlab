import { useQuery } from "@tanstack/react-query";
import { createContext, type ReactNode } from "react";
import { signIn } from "../../api/auth";
import type { UserOut, WorkspaceOut } from "../../api/types";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";

export interface Session {
  user: UserOut;
  workspaces: WorkspaceOut[];
  workspace: WorkspaceOut | undefined;
}

export const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const query = useQuery({
    queryKey: ["session"],
    queryFn: signIn,
    staleTime: Infinity,
    retry: false,
  });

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
    workspace: query.data.workspaces[0],
  };

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
