import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";
import { loadFailed } from "../../api/errors";
import type { FileOut } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { LoadMore } from "../../components/LoadMore";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { canDelete, canEdit } from "../../lib/roles";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useSession } from "../auth/hooks";
import { inboxQuery } from "../files/api";
import { FileRow } from "../files/FilesSection";
import { AssignForm } from "./AssignForm";

interface Attached {
  text: string;
  sampleId: string;
}

export function InboxPage() {
  useBackButton();
  const { user, workspace } = useSession();

  if (!workspace) {
    return <EmptyState message={fa.inbox.empty} />;
  }

  return (
    <InboxList
      ws={workspace.id}
      userId={user.id}
      editable={canEdit(workspace.role)}
      admin={canDelete(workspace.role)}
    />
  );
}

interface InboxListProps {
  ws: string;
  userId: string;
  editable: boolean;
  admin: boolean;
}

function InboxList({ ws, userId, editable, admin }: InboxListProps) {
  const navigate = useNavigate();
  const query = useInfiniteQuery(inboxQuery(ws));
  // Only one file has its form open, so there is only one main button.
  const [openId, setOpenId] = useState<string | null>(null);
  const [attached, setAttached] = useState<Attached | null>(null);
  const files = query.data?.pages.flatMap((page) => page.items) ?? [];

  function toggle(file: FileOut) {
    haptic.tap();
    setAttached(null);
    setOpenId((current) => (current === file.id ? null : file.id));
  }

  return (
    <main className="space-y-4 px-4 py-6 text-start">
      <header>
        <h1 className="text-xl font-bold text-text">{fa.inbox.title}</h1>
        <p className="mt-1 text-sm text-hint">{fa.inbox.intro}</p>
      </header>

      {attached ? (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-xl bg-section-bg px-4 py-3"
        >
          <p className="min-w-0 break-words text-sm text-text">{attached.text}</p>
          <button
            type="button"
            onClick={() => {
              haptic.tap();
              void navigate(`/s/${attached.sampleId}`);
            }}
            className="shrink-0 rounded-lg py-1 text-sm font-medium text-accent active:opacity-70"
          >
            {fa.inbox.openSample}
          </button>
        </div>
      ) : null}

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
      ) : files.length === 0 ? (
        <EmptyState message={fa.inbox.empty} />
      ) : (
        <div>
          <Section>
            {files.map((file) => (
              <FileRow
                key={file.id}
                ws={ws}
                file={file}
                fromRun={false}
                deletable={editable && (file.uploaded_by === userId || admin)}
                action={
                  editable ? (
                    <button
                      type="button"
                      aria-expanded={openId === file.id}
                      onClick={() => {
                        toggle(file);
                      }}
                      className="rounded-lg py-1 text-sm font-medium text-accent active:opacity-70"
                    >
                      {openId === file.id ? fa.inbox.close : fa.inbox.assign}
                    </button>
                  ) : null
                }
              >
                {openId === file.id ? (
                  <AssignForm
                    ws={ws}
                    fileId={file.id}
                    onAttached={(sample) => {
                      setOpenId(null);
                      setAttached({
                        text: fa.inbox.attached(file.original_name, sample.code),
                        sampleId: sample.id,
                      });
                    }}
                  />
                ) : null}
              </FileRow>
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
    </main>
  );
}
