import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { loadFailed } from "../../api/errors";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ListItem } from "../../components/ListItem";
import { LoadMore } from "../../components/LoadMore";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatDateTime } from "../../lib/format";
import { haptic } from "../../telegram/haptics";
import { useTestTypeMap } from "../testTypes/api";
import { runQuery, sampleRunsQuery } from "./api";
import { RunStatusBadge } from "./RunStatusBadge";

interface RunListProps {
  ws: string;
  sampleId: string;
}

export function RunList({ ws, sampleId }: RunListProps) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const runsQuery = useInfiniteQuery(sampleRunsQuery(ws, sampleId));
  const { data: testTypes } = useTestTypeMap();

  if (runsQuery.isPending) {
    return (
      <Section title={fa.runs.title}>
        <ScreenSkeleton />
      </Section>
    );
  }

  if (!runsQuery.data || loadFailed(runsQuery)) {
    return (
      <Section title={fa.runs.title}>
        <ErrorScreen
          message={fa.common.actionFailed}
          actionText={fa.common.retry}
          onAction={() => {
            void runsQuery.refetch();
          }}
        />
      </Section>
    );
  }

  const runs = runsQuery.data.pages.flatMap((page) => page.items);

  return (
    <Section title={fa.runs.title}>
      {runs.length === 0 ? (
        <EmptyState message={fa.runs.empty} />
      ) : (
        <>
          {runs.map((run) => {
            const title = testTypes?.get(run.test_type_code)?.name_fa ?? run.test_type_code;
            const time = formatDateTime(run.run_at);
            const subtitle =
              run.attempt_no > 1 ? `${time} · ${fa.runs.attempt(run.attempt_no)}` : time;
            return (
              <ListItem
                key={run.id}
                title={title}
                subtitle={subtitle}
                trailing={<RunStatusBadge status={run.status} />}
                onClick={() => {
                  haptic.tap();
                  void navigate(`/r/${run.id}`);
                }}
                onPrefetch={() => {
                  void queryClient.prefetchQuery(runQuery(ws, run.id));
                }}
              />
            );
          })}
          <LoadMore
            hasNextPage={runsQuery.hasNextPage}
            isLoading={runsQuery.isFetchingNextPage}
            onLoadMore={() => void runsQuery.fetchNextPage()}
          />
        </>
      )}
    </Section>
  );
}
