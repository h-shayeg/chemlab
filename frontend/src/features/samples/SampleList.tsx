import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";
import { loadFailed } from "../../api/errors";
import type { SampleStatus } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ListItem } from "../../components/ListItem";
import { LoadMore } from "../../components/LoadMore";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatDate } from "../../lib/format";
import { haptic } from "../../telegram/haptics";
import { sampleListQuery, sampleQuery } from "./api";
import { SampleStatusBadge } from "./SampleStatusBadge";

const FILTER_OPTIONS: ReadonlyArray<{ value: SampleStatus | null; label: string }> = [
  { value: null, label: fa.samples.all },
  { value: "planned", label: fa.samples.status.planned },
  { value: "done", label: fa.samples.status.done },
  { value: "failed", label: fa.samples.status.failed },
];

interface SampleListProps {
  ws: string;
  projectId: string;
}

export function SampleList({ ws, projectId }: SampleListProps) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<SampleStatus | null>(null);
  const query = useInfiniteQuery(sampleListQuery(ws, projectId, status));
  const items = query.data ? query.data.pages.flatMap((page) => page.items) : [];

  return (
    <div className="space-y-3">
      <h2 className="px-1 text-xs font-semibold text-section-header">{fa.samples.title}</h2>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {FILTER_OPTIONS.map((option) => {
          const active = status === option.value;
          return (
            <button
              key={option.value ?? "all"}
              type="button"
              aria-pressed={active}
              onClick={() => {
                if (status !== option.value) {
                  haptic.tap();
                  setStatus(option.value);
                }
              }}
              className={`shrink-0 rounded-full px-3.5 py-1.5 text-sm font-medium transition-opacity active:opacity-70 ${
                active ? "bg-button text-button-text" : "bg-secondary-bg text-text"
              }`}
            >
              {option.label}
            </button>
          );
        })}
      </div>

      {query.isPending ? (
        <ScreenSkeleton />
      ) : loadFailed(query) ? (
        <ErrorScreen
          message={fa.session.error}
          actionText={fa.common.retry}
          onAction={() => {
            void query.refetch();
          }}
        />
      ) : items.length === 0 ? (
        <EmptyState message={fa.samples.empty} />
      ) : (
        <>
          <Section>
            {items.map((sample) => (
              <ListItem
                key={sample.id}
                title={<bdi dir="ltr">{sample.code}</bdi>}
                subtitle={`${sample.material_name} · ${formatDate(sample.synthesis_date)}`}
                trailing={<SampleStatusBadge status={sample.status} />}
                onClick={() => {
                  haptic.tap();
                  void navigate(`/s/${sample.id}`);
                }}
                onPrefetch={() => {
                  void queryClient.prefetchQuery(sampleQuery(ws, sample.id));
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
        </>
      )}
    </div>
  );
}
