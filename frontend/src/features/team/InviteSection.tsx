import { useQuery } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { ApiError } from "../../api/errors";
import type { AssignableRole } from "../../api/types";
import { Section } from "../../components/Section";
import { Segmented, type SegmentedOption } from "../../components/Segmented";
import { fa } from "../../i18n/fa";
import { formatDate } from "../../lib/format";
import { confirm } from "../../telegram/confirm";
import { haptic } from "../../telegram/haptics";
import { WebApp } from "../../telegram/sdk";
import { useMainButton } from "../../telegram/useMainButton";
import { shareUrl } from "../invite/InvitePage";
import { invitesQuery, useCreateInvite, useRevokeInvite } from "./api";

interface InviteSectionProps {
  ws: string;
  teamName: string;
  roles: SegmentedOption<AssignableRole>[];
}

function failureText(error: unknown): string {
  if (error instanceof ApiError && error.code === "QUOTA_EXCEEDED") {
    return fa.team.full;
  }
  if (error instanceof ApiError && error.code === "NOT_CONFIGURED") {
    return fa.team.noBot;
  }
  return fa.common.actionFailed;
}

export function InviteSection({ ws, teamName, roles }: InviteSectionProps) {
  const [role, setRole] = useState<AssignableRole>("member");
  const [copy, setCopy] = useState<"idle" | "copied" | "failed">("idle");
  const pending = useQuery(invitesQuery(ws));
  const create = useCreateInvite(ws);
  const revoke = useRevokeInvite(ws);
  const link = create.data?.link;

  const { mutate, isPending } = create;
  const onMain = useCallback(() => {
    haptic.tap();
    if (link) {
      WebApp.openTelegramLink(shareUrl(link, fa.team.message(teamName)));
    } else {
      mutate(role, { onError: () => haptic.error() });
    }
  }, [link, teamName, mutate, role]);
  useMainButton(link ? fa.team.sendLink : fa.team.makeLink, onMain, {
    enabled: !isPending,
    loading: isPending,
  });

  function reset() {
    setCopy("idle");
    create.reset();
  }

  async function handleCopy(text: string) {
    try {
      // Throws when the WebView has no clipboard at all, as well as when it refuses.
      await navigator.clipboard.writeText(text);
    } catch {
      haptic.error();
      setCopy("failed");
      return;
    }
    haptic.success();
    setCopy("copied");
  }

  async function onRevoke(id: string) {
    if (!(await confirm(fa.team.confirmRevoke))) {
      return;
    }
    // The link on screen may be the one being cancelled.
    if (id === create.data?.id) {
      reset();
    }
    revoke.mutate(id, { onError: () => haptic.error() });
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <h2 className="px-1 text-xs font-medium text-section-header">{fa.team.inviteTitle}</h2>
        <Segmented
          label={fa.team.roleLabel}
          options={roles}
          value={role}
          onChange={(next) => {
            setRole(next);
            reset();
          }}
        />
        <p className="px-1 text-xs text-hint">{fa.team.inviteHint}</p>
      </div>

      {create.isError ? (
        <p role="alert" className="px-1 text-sm text-destructive">
          {failureText(create.error)}
        </p>
      ) : null}

      {link ? (
        <Section>
          <p
            dir="ltr"
            className="select-text break-all border-b border-secondary-bg px-4 py-3 text-start text-sm text-text"
          >
            {link.replace(/^https:\/\//, "")}
          </p>
          <button
            type="button"
            onClick={() => {
              void handleCopy(link);
            }}
            className="w-full border-b border-secondary-bg px-4 py-3 text-start text-sm font-medium text-accent active:opacity-70"
          >
            <span aria-live="polite">
              {copy === "copied" ? `✓ ${fa.invite.copied}` : fa.invite.copy}
            </span>
          </button>
          <button
            type="button"
            onClick={() => {
              haptic.tap();
              reset();
            }}
            className="w-full px-4 py-3 text-start text-sm font-medium text-accent active:opacity-70"
          >
            {fa.team.anotherLink}
          </button>
        </Section>
      ) : null}
      {copy === "failed" ? (
        <p role="alert" className="px-1 text-sm text-destructive">
          {fa.invite.copyFailed}
        </p>
      ) : null}

      {pending.data && pending.data.length > 0 ? (
        <Section title={fa.team.pending}>
          {pending.data.map((invite) => (
            <div
              key={invite.id}
              className="flex items-center justify-between gap-3 border-b border-secondary-bg px-4 py-3 last:border-b-0"
            >
              <span className="text-sm text-text">
                {fa.team.roles[invite.role]}
                <span className="ms-2 text-hint">
                  {fa.team.expires(formatDate(invite.expires_at.slice(0, 10)))}
                </span>
              </span>
              <button
                type="button"
                onClick={() => {
                  void onRevoke(invite.id);
                }}
                className="shrink-0 text-sm font-medium text-destructive active:opacity-70"
              >
                {fa.team.revoke}
              </button>
            </div>
          ))}
        </Section>
      ) : null}
    </div>
  );
}
