import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router";
import type { AdminStats } from "../../api/types";
import { Badge } from "../../components/Badge";
import { EmptyState } from "../../components/EmptyState";
import { InfoRow } from "../../components/InfoRow";
import { ListItem } from "../../components/ListItem";
import { LoadMore } from "../../components/LoadMore";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatBytes } from "../../lib/format";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { statsQuery, userListQuery } from "./api";
import { AdminError, userName } from "./common";

const SEARCH_DELAY_MS = 300;

export function AdminPage() {
  useBackButton();
  const navigate = useNavigate();
  const stats = useQuery(statsQuery());

  if (stats.isPending) {
    return <ScreenSkeleton />;
  }
  if (stats.isError) {
    return (
      <AdminError
        error={stats.error}
        onRetry={() => {
          void stats.refetch();
        }}
      />
    );
  }

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      <h1 className="text-xl font-bold text-text">{fa.admin.title}</h1>
      <Stats stats={stats.data} />
      <Section>
        <ListItem
          title={fa.admin.settings}
          onClick={() => {
            haptic.tap();
            void navigate("/admin/settings");
          }}
        />
      </Section>
      <Users />
    </main>
  );
}

function Stats({ stats }: { stats: AdminStats }) {
  const rows: [string, number][] = [
    [fa.admin.users, stats.users],
    [fa.admin.newUsers, stats.new_users_7d],
    [fa.admin.activeUsers, stats.active_users_7d],
    [fa.admin.blockedUsers, stats.blocked_users],
    [fa.admin.teams, stats.teams],
    [fa.admin.projects, stats.projects],
    [fa.admin.samples, stats.samples],
    [fa.admin.runs, stats.runs],
  ];
  return (
    <Section title={fa.admin.stats}>
      {rows.map(([label, value]) => (
        <InfoRow key={label} label={label} value={value.toLocaleString("fa-IR")} />
      ))}
      <InfoRow label={fa.admin.storageUsed} value={formatBytes(stats.storage_used_bytes)} />
    </Section>
  );
}

function Users() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [q, setQ] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => setQ(text.trim()), SEARCH_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [text]);

  const query = useInfiniteQuery(userListQuery(q));
  const users = query.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <div className="space-y-2">
      <input
        type="search"
        aria-label={fa.admin.search}
        placeholder={fa.admin.searchHint}
        value={text}
        maxLength={64}
        onChange={(event) => setText(event.target.value)}
        className="w-full rounded-xl bg-section-bg px-3 py-2.5 text-base text-text outline-none ring-1 ring-secondary-bg placeholder:text-hint focus:ring-accent"
      />
      {query.isPending ? (
        <ScreenSkeleton />
      ) : query.isError && !query.data ? (
        <p role="alert" className="px-1 text-sm text-destructive">
          {fa.session.error}
        </p>
      ) : users.length === 0 ? (
        <EmptyState message={fa.admin.noUsers} />
      ) : (
        <div>
          <Section title={fa.admin.users}>
            {users.map((user) => (
              <ListItem
                key={user.id}
                title={userName(user)}
                subtitle={
                  user.username
                    ? `@${user.username}`
                    : `${fa.admin.telegramId}: ${user.telegram_id}`
                }
                trailing={
                  user.is_blocked ? (
                    <Badge tone="warning">{fa.admin.blocked}</Badge>
                  ) : user.is_platform_admin ? (
                    <Badge tone="accent">{fa.admin.adminBadge}</Badge>
                  ) : undefined
                }
                onClick={() => {
                  haptic.tap();
                  void navigate(`/admin/users/${user.id}`);
                }}
              />
            ))}
          </Section>
          <LoadMore
            hasNextPage={query.hasNextPage}
            isLoading={query.isFetchingNextPage}
            onLoadMore={() => {
              void query.fetchNextPage();
            }}
          />
        </div>
      )}
    </div>
  );
}
