import { useSyncExternalStore } from "react";
import { fa } from "../i18n/fa";

function subscribe(onChange: () => void): () => void {
  window.addEventListener("online", onChange);
  window.addEventListener("offline", onChange);
  return () => {
    window.removeEventListener("online", onChange);
    window.removeEventListener("offline", onChange);
  };
}

export function OfflineNotice() {
  const online = useSyncExternalStore(subscribe, () => navigator.onLine);

  return online ? null : (
    <p role="status" className="bg-secondary-bg px-4 py-2 text-center text-xs text-hint">
      {fa.common.offline}
    </p>
  );
}
