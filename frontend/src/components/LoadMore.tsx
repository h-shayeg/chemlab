import { fa } from "../i18n/fa";

interface LoadMoreProps {
  hasNextPage: boolean;
  isLoading: boolean;
  onLoadMore: () => void;
}

export function LoadMore({ hasNextPage, isLoading, onLoadMore }: LoadMoreProps) {
  if (!hasNextPage) {
    return null;
  }

  return (
    <div className="pt-3 text-center">
      <button
        type="button"
        onClick={onLoadMore}
        disabled={isLoading}
        aria-busy={isLoading}
        className="rounded-lg px-4 py-2 text-sm font-medium text-accent active:opacity-70 disabled:opacity-50"
      >
        {isLoading ? `${fa.common.loadMore}…` : fa.common.loadMore}
      </button>
    </div>
  );
}
