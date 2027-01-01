import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";
import { loadFailed } from "../../api/errors";
import type { AssignableRole, MemberOut, Role, WorkspaceOut } from "../../api/types";
import { Badge } from "../../components/Badge";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ListItem } from "../../components/ListItem";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { Segmented, type SegmentedOption } from "../../components/Segmented";
import { fa } from "../../i18n/fa";
import { canDelete, canManage } from "../../lib/roles";
import { confirm } from "../../telegram/confirm";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useSession } from "../auth/hooks";
import { membersQuery, useChangeRole, useRemoveMember } from "./api";
import { InviteSection } from "./InviteSection";
import { RenameTeam } from "./RenameTeam";

const ASSIGNABLE: readonly AssignableRole[] = ["viewer", "member", "admin"];

function roleOptions(actor: Role): SegmentedOption<AssignableRole>[] {
  return ASSIGNABLE.filter((role) => canManage(actor, role)).map((value) => ({
    value,
    label: fa.team.roles[value],
  }));
}

function displayName(member: MemberOut): string {
  const full = [member.first_name, member.last_name].filter(Boolean).join(" ");
  return full || member.username || fa.team.unnamed;
}

export function TeamPage() {
  useBackButton();
  const { user, workspace } = useSession();

  if (workspace?.kind !== "team") {
    return (
      <main className="px-4 py-6">
        <EmptyState message={fa.team.newTeamHint} />
      </main>
    );
  }
  return <Team key={workspace.id} workspace={workspace} userId={user.id} />;
}

function Team({ workspace, userId }: { workspace: WorkspaceOut; userId: string }) {
  const { id: ws, role, name } = workspace;
  const navigate = useNavigate();
  const { refreshWorkspaces } = useSession();
  const query = useQuery(membersQuery(ws));
  const changeRole = useChangeRole(ws);
  const removeMember = useRemoveMember(ws);
  const leaveTeam = useRemoveMember(ws);
  // Only one member has their controls open at a time.
  const [openId, setOpenId] = useState<string | null>(null);

  if (query.isPending) {
    return <ScreenSkeleton />;
  }
  if (!query.data || loadFailed(query)) {
    return (
      <ErrorScreen
        message={fa.session.error}
        actionText={fa.common.retry}
        onAction={() => {
          refreshWorkspaces().catch(() => {});
          void query.refetch();
        }}
      />
    );
  }

  const { items, limit } = query.data;
  const failed = changeRole.isError || removeMember.isError || leaveTeam.isError;

  async function remove(member: MemberOut) {
    if (!(await confirm(fa.team.confirmRemove(displayName(member))))) {
      return;
    }
    removeMember.mutate(member.user_id, {
      onSuccess: () => {
        haptic.success();
        setOpenId(null);
      },
      onError: () => haptic.error(),
    });
  }

  async function leave() {
    if (!(await confirm(fa.team.confirmLeave))) {
      return;
    }
    try {
      await leaveTeam.mutateAsync(userId);
    } catch {
      haptic.error();
      return;
    }
    haptic.success();
    // Without the team in the list, the session falls back to the personal workspace.
    await refreshWorkspaces().catch(() => {});
    void navigate("/", { replace: true });
  }

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      <header>
        <h1 className="text-xl font-bold text-text">{fa.team.membersTitle(name)}</h1>
        <p className="mt-1 text-sm text-hint">{fa.team.count(items.length, limit)}</p>
      </header>

      {failed ? (
        <p role="alert" className="rounded-xl bg-destructive/15 px-3 py-2 text-sm text-destructive">
          {fa.common.actionFailed}
        </p>
      ) : null}

      <Section>
        {items.map((member) => {
          const self = member.user_id === userId;
          const manageable = !self && canManage(role, member.role);
          return (
            <div key={member.user_id} className="border-b border-secondary-bg last:border-b-0">
              <ListItem
                title={self ? `${displayName(member)} (${fa.team.you})` : displayName(member)}
                subtitle={member.username ? `@${member.username}` : null}
                trailing={<Badge>{fa.team.roles[member.role]}</Badge>}
                disabled={!manageable}
                onClick={() => {
                  haptic.tap();
                  setOpenId(openId === member.user_id ? null : member.user_id);
                }}
              />
              {manageable && openId === member.user_id ? (
                <div className="space-y-3 px-4 pb-3">
                  <Segmented
                    label={fa.team.roleLabel}
                    options={roleOptions(role)}
                    value={member.role as AssignableRole}
                    onChange={(next) => {
                      changeRole.mutate(
                        { userId: member.user_id, role: next },
                        { onError: () => haptic.error() },
                      );
                    }}
                  />
                  <button
                    type="button"
                    disabled={removeMember.isPending}
                    onClick={() => {
                      void remove(member);
                    }}
                    className="py-1 text-sm font-medium text-destructive active:opacity-70 disabled:opacity-50"
                  >
                    {fa.team.remove}
                  </button>
                </div>
              ) : null}
            </div>
          );
        })}
      </Section>

      {canDelete(role) ? (
        <>
          <p className="px-1 text-xs text-hint">{fa.team.roleHint}</p>
          <InviteSection ws={ws} teamName={name} roles={roleOptions(role)} />
          <RenameTeam ws={ws} name={name} />
        </>
      ) : null}

      {role === "owner" ? null : (
        <button
          type="button"
          disabled={leaveTeam.isPending}
          onClick={() => {
            void leave();
          }}
          className="py-1 text-sm font-medium text-destructive active:opacity-70 disabled:opacity-50"
        >
          {fa.team.leave}
        </button>
      )}
    </main>
  );
}
