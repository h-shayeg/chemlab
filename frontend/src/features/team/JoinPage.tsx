import { useMutation, useQuery } from "@tanstack/react-query";
import { useCallback } from "react";
import { useNavigate, useParams } from "react-router";
import { api } from "../../api/client";
import { ApiError, unwrap } from "../../api/errors";
import type { components } from "../../api/schema";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { joinQuery } from "./api";

type Preview = components["schemas"]["InvitePreviewOut"];

function isInvalid(error: unknown): boolean {
  // 422: not even shaped like one of our tokens.
  return error instanceof ApiError && (error.status === 404 || error.status === 422);
}

function Message({ text }: { text: string }) {
  return (
    <main className="px-4 py-6">
      <EmptyState message={text} />
    </main>
  );
}

export function JoinPage() {
  useBackButton();
  const { token = "" } = useParams();
  const query = useQuery(joinQuery(token));

  if (query.isPending) {
    return <ScreenSkeleton />;
  }
  if (isInvalid(query.error)) {
    return <Message text={fa.team.invalid} />;
  }
  if (!query.data) {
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
  return <Join token={token} preview={query.data} />;
}

function Join({ token, preview }: { token: string; preview: Preview }) {
  const navigate = useNavigate();
  const { selectWorkspace, refreshWorkspaces } = useSession();
  const accept = useMutation({
    mutationFn: async () => {
      const team = unwrap(await api.POST("/invites/accept", { body: { token } }));
      await refreshWorkspaces();
      return team;
    },
    onSuccess: (team) => {
      haptic.success();
      selectWorkspace(team.id);
      void navigate("/", { replace: true });
    },
    onError: () => haptic.error(),
  });

  const { mutate, isPending } = accept;
  const join = useCallback(() => mutate(), [mutate]);
  useMainButton(preview.already_member ? fa.team.open : fa.team.join, join, {
    enabled: !isPending,
    loading: isPending,
  });

  let failure: string | null = null;
  if (accept.error) {
    if (isInvalid(accept.error)) {
      failure = fa.team.invalid;
    } else if (accept.error instanceof ApiError && accept.error.code === "QUOTA_EXCEEDED") {
      failure = fa.team.full;
    } else {
      failure = fa.common.actionFailed;
    }
  }

  return (
    <main className="space-y-3 px-4 py-10 text-center">
      <h1 className="text-xl font-bold text-text">{fa.team.joinTitle(preview.workspace_name)}</h1>
      {preview.already_member ? (
        <p className="text-base text-text">{fa.team.alreadyMember}</p>
      ) : (
        <>
          <p className="text-base text-text">{fa.team.joinAs(fa.team.roles[preview.role])}</p>
          {preview.inviter_name ? (
            <p className="text-sm text-hint">{fa.team.invitedBy(preview.inviter_name)}</p>
          ) : null}
        </>
      )}
      {failure ? (
        <p role="alert" className="text-sm text-destructive">
          {failure}
        </p>
      ) : null}
    </main>
  );
}
