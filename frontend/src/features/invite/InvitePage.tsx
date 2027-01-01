import { useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { loadFailed } from "../../api/errors";
import type { InviteOut } from "../../api/types";
import { ErrorScreen } from "../../components/ErrorScreen";
import { InfoRow } from "../../components/InfoRow";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { WebApp } from "../../telegram/sdk";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { inviteQuery } from "./api";

const COPIED_MS = 2000;

export function shareUrl(link: string, text: string): string {
  return `https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`;
}

export function InvitePage() {
  useBackButton();
  const query = useQuery(inviteQuery());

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
  return <Invite invite={query.data} />;
}

function Invite({ invite }: { invite: InviteOut }) {
  const [copy, setCopy] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const send = useCallback(() => {
    haptic.tap();
    WebApp.openTelegramLink(shareUrl(invite.link, fa.invite.message));
  }, [invite.link]);
  useMainButton(fa.invite.send, send, { enabled: true, loading: false });

  async function handleCopy() {
    window.clearTimeout(timer.current);
    try {
      // Throws when the WebView has no clipboard at all, as well as when it refuses.
      await navigator.clipboard.writeText(invite.link);
    } catch {
      haptic.error();
      setCopy("failed");
      return;
    }
    haptic.success();
    setCopy("copied");
    timer.current = window.setTimeout(() => setCopy("idle"), COPIED_MS);
  }

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      <header className="space-y-2">
        <h1 className="text-xl font-bold text-text">{fa.invite.title}</h1>
        <p className="text-base text-text">{fa.invite.intro}</p>
        <p className="text-sm text-hint">{fa.invite.privacy}</p>
      </header>

      <div className="space-y-2">
        <Section title={fa.invite.linkTitle}>
          <p
            dir="ltr"
            className="select-text break-all border-b border-secondary-bg px-4 py-3 text-start text-sm text-text"
          >
            {invite.link.replace(/^https:\/\//, "")}
          </p>
          <button
            type="button"
            onClick={() => {
              void handleCopy();
            }}
            className="w-full px-4 py-3 text-start text-sm font-medium text-accent active:opacity-70"
          >
            <span aria-live="polite">
              {copy === "copied" ? `✓ ${fa.invite.copied}` : fa.invite.copy}
            </span>
          </button>
        </Section>
        {copy === "failed" ? (
          <p role="alert" className="px-1 text-sm text-destructive">
            {fa.invite.copyFailed}
          </p>
        ) : null}
      </div>

      <div className="space-y-2">
        <Section title={fa.invite.statsTitle}>
          {invite.invited_count > 0 ? (
            <InfoRow
              label={fa.invite.joinedLabel}
              value={fa.invite.joinedCount(invite.invited_count)}
            />
          ) : (
            <p className="px-4 py-3 text-sm text-subtitle">{fa.invite.nobody}</p>
          )}
        </Section>
        <p className="px-1 text-xs text-hint">{fa.invite.countHint}</p>
      </div>
    </main>
  );
}
