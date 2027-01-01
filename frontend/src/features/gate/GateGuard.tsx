import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { loadFailed } from "../../api/errors";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";
import { getGate } from "./api";
import { GatePage } from "./GatePage";

export function GateGuard({ children }: { children: ReactNode }) {
  const query = useQuery({
    queryKey: ["gate"],
    queryFn: () => getGate(false),
  });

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

  if (!query.data.member) {
    return <GatePage channelUrl={query.data.channel_url} />;
  }

  return <>{children}</>;
}
