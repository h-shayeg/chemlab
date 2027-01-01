import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";
import { api } from "../../api/client";
import { unwrapEmpty } from "../../api/errors";
import type { AdminUser, AdminWorkspace } from "../../api/types";
import { InfoRow } from "../../components/InfoRow";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatBytes, formatDateTime } from "../../lib/format";
import { confirm } from "../../telegram/confirm";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { MIB, userQuery } from "./api";
import { NumberInput, Toggle } from "./Controls";
import { AdminError, parseWhole, userName } from "./common";

const MAX_QUOTA_MIB = 10 * 1024 * 1024;

export function AdminUserPage() {
  useBackButton();
  const { userId = "" } = useParams();
  const query = useQuery(userQuery(userId));

  if (query.isPending) {
    return <ScreenSkeleton />;
  }
  if (!query.data) {
    return (
      <AdminError
        error={query.error}
        onRetry={() => {
          void query.refetch();
        }}
      />
    );
  }
  return <User key={userId} detail={query.data} />;
}

function User({ detail }: { detail: AdminUser }) {
  const { user, workspaces } = detail;

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      <h1 className="text-xl font-bold text-text">{userName(user)}</h1>
      <Section>
        <InfoRow label={fa.admin.telegramId} value={<bdi>{user.telegram_id}</bdi>} />
        {user.username ? (
          <InfoRow label={fa.admin.username} value={<bdi>@{user.username}</bdi>} />
        ) : null}
        <InfoRow label={fa.admin.joined} value={formatDateTime(user.created_at)} />
        {user.last_seen_at ? (
          <InfoRow label={fa.admin.lastSeen} value={formatDateTime(user.last_seen_at)} />
        ) : null}
        <InfoRow label={fa.admin.invited} value={detail.invited_count.toLocaleString("fa-IR")} />
      </Section>
      {/* The server refuses to block an admin, so the button is not offered. */}
      {user.is_platform_admin ? null : <BlockButton detail={detail} />}
      <div className="space-y-4">
        <h2 className="px-1 text-xs font-medium text-section-header">{fa.admin.workspaces}</h2>
        {workspaces.map((workspace) => (
          <Workspace key={workspace.id} workspace={workspace} />
        ))}
      </div>
    </main>
  );
}

function BlockButton({ detail }: { detail: AdminUser }) {
  const { user } = detail;
  const queryClient = useQueryClient();
  const change = useMutation({
    mutationFn: async (blocked: boolean) => {
      unwrapEmpty(
        await api.PUT("/admin/users/{user_id}/blocked", {
          params: { path: { user_id: user.id } },
          body: { blocked },
        }),
      );
    },
    onSuccess: async () => {
      haptic.success();
      await queryClient.invalidateQueries({ queryKey: ["admin"] });
    },
    onError: () => haptic.error(),
  });

  async function toggle() {
    const name = userName(user);
    const question = user.is_blocked ? fa.admin.confirmUnblock(name) : fa.admin.confirmBlock(name);
    if (await confirm(question)) {
      change.mutate(!user.is_blocked);
    }
  }

  return (
    <div className="space-y-1.5">
      <button
        type="button"
        disabled={change.isPending}
        onClick={() => {
          haptic.tap();
          void toggle();
        }}
        className={`w-full rounded-xl bg-section-bg px-4 py-3 text-sm font-medium active:opacity-70 disabled:opacity-50 ${
          user.is_blocked ? "text-accent" : "text-destructive"
        }`}
      >
        {user.is_blocked ? fa.admin.unblock : fa.admin.block}
      </button>
      {change.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {fa.common.actionFailed}
        </p>
      ) : null}
    </div>
  );
}

function Workspace({ workspace }: { workspace: AdminWorkspace }) {
  const override = workspace.storage_quota_override_bytes;
  const [quota, setQuota] = useState(override === null ? "" : String(Math.round(override / MIB)));
  const [skipGate, setSkipGate] = useState(workspace.channel_gate_exempt);
  const [invalid, setInvalid] = useState(false);
  const queryClient = useQueryClient();
  const personal = workspace.kind === "personal";

  const save = useMutation({
    mutationFn: async (bytes: number | null) => {
      unwrapEmpty(
        await api.PUT("/admin/workspaces/{workspace_id}/limits", {
          params: { path: { workspace_id: workspace.id } },
          body: { storage_quota_bytes: bytes, channel_gate_exempt: skipGate },
        }),
      );
    },
    onSuccess: async () => {
      haptic.success();
      await queryClient.invalidateQueries({ queryKey: ["admin", "user"] });
    },
    onError: () => haptic.error(),
  });

  function submit() {
    const empty = quota.trim() === "";
    const mib = empty ? null : parseWhole(quota, 0, MAX_QUOTA_MIB);
    if (!empty && mib === null) {
      haptic.error();
      setInvalid(true);
      return;
    }
    setInvalid(false);
    save.mutate(mib === null ? null : mib * MIB);
  }

  return (
    <form
      noValidate
      aria-label={workspace.name}
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
      className="space-y-3"
    >
      <Section>
        <InfoRow
          label={personal ? fa.team.personal : fa.team.teamKind}
          value={<bdi>{workspace.name}</bdi>}
        />
        <InfoRow
          label={fa.admin.used}
          value={fa.admin.usage(
            formatBytes(workspace.storage_used_bytes),
            formatBytes(workspace.storage_quota_bytes),
          )}
        />
        {personal ? null : (
          <InfoRow
            label={fa.admin.members}
            value={workspace.member_count.toLocaleString("fa-IR")}
          />
        )}
      </Section>
      <NumberInput
        label={fa.admin.quota}
        value={quota}
        onChange={(value) => {
          setQuota(value);
          save.reset();
        }}
        hint={fa.admin.quotaHint}
        error={invalid ? fa.admin.badNumber(0, MAX_QUOTA_MIB) : undefined}
      />
      {personal ? (
        <Toggle
          label={fa.admin.skipGate}
          pressed={skipGate}
          onChange={(value) => {
            haptic.tap();
            setSkipGate(value);
            save.reset();
          }}
        />
      ) : null}
      <button
        type="submit"
        disabled={save.isPending}
        className="w-full rounded-xl bg-button px-4 py-2.5 text-sm font-medium text-button-text active:opacity-70 disabled:opacity-50"
      >
        {fa.common.save}
      </button>
      <p aria-live="polite" className="text-sm text-hint">
        {save.isSuccess ? fa.admin.saved : ""}
      </p>
      {save.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {fa.common.saveFailed}
        </p>
      ) : null}
    </form>
  );
}
