import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { useNavigate, useParams } from "react-router";
import { ApiError } from "../../api/errors";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";
import { useBackButton } from "../../telegram/useBackButton";
import { useSession } from "../auth/hooks";
import { qrTargetQuery } from "./api";

export function QrOpenPage() {
  useBackButton();
  const { token = "" } = useParams();
  const navigate = useNavigate();
  const { selectWorkspace } = useSession();
  const query = useQuery(qrTargetQuery(token));

  useEffect(() => {
    if (query.data) {
      selectWorkspace(query.data.workspace_id);
      void navigate(`/s/${query.data.sample_id}`, { replace: true });
    }
  }, [query.data, navigate, selectWorkspace]);

  if (query.isError) {
    const status = query.error instanceof ApiError ? query.error.status : null;
    // 422: not even shaped like one of our codes.
    if (status === 404 || status === 422) {
      return (
        <main className="px-4 py-6">
          <EmptyState message={fa.qr.notFound} />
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

  return <ScreenSkeleton />;
}
