import { useNavigate } from "react-router";
import { ApiError } from "../../api/errors";
import type { AdminUserSummary } from "../../api/types";
import { ErrorScreen } from "../../components/ErrorScreen";
import { fa } from "../../i18n/fa";
import { parseNumber } from "../../lib/numbers";

export function AdminError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const navigate = useNavigate();
  if (error instanceof ApiError && error.status === 403) {
    return (
      <ErrorScreen
        message={fa.admin.forbidden}
        actionText={fa.home.title}
        onAction={() => {
          void navigate("/", { replace: true });
        }}
      />
    );
  }
  return <ErrorScreen message={fa.session.error} actionText={fa.common.retry} onAction={onRetry} />;
}

export function userName(user: AdminUserSummary): string {
  const name = [user.first_name, user.last_name].filter(Boolean).join(" ");
  return name || user.username || fa.admin.unnamed;
}

/** A whole number within bounds, typed with Persian or Latin digits; otherwise null. */
export function parseWhole(text: string, min: number, max: number): number | null {
  const value = parseNumber(text);
  return value !== null && Number.isInteger(value) && value >= min && value <= max ? value : null;
}
