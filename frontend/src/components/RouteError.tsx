import { fa } from "../i18n/fa";
import { ErrorScreen } from "./ErrorScreen";

interface RouteErrorProps {
  onRetry?: () => void;
}

function reloadPage() {
  window.location.reload();
}

export function RouteError({ onRetry = reloadPage }: RouteErrorProps) {
  return (
    <ErrorScreen
      message={fa.common.pageLoadFailed}
      actionText={fa.common.retry}
      onAction={onRetry}
    />
  );
}
