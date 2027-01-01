import { useNavigate } from "react-router";
import type { ReportScope } from "../../api/types";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";

/** Opens the report screen of a project, sample or run. */
export function ReportButton({ scope, scopeId }: { scope: ReportScope; scopeId: string }) {
  const navigate = useNavigate();
  return (
    <button
      type="button"
      onClick={() => {
        haptic.tap();
        void navigate(`/report/${scope}/${scopeId}`);
      }}
      className="shrink-0 rounded-lg px-2 py-1 text-sm font-medium text-accent active:opacity-70"
    >
      {fa.reports.title}
    </button>
  );
}
