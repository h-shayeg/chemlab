import type { RunStatus } from "../../api/types";
import { Badge } from "../../components/Badge";
import { fa } from "../../i18n/fa";

const STATUS_TONE: Record<RunStatus, "neutral" | "accent" | "warning"> = {
  pending: "neutral",
  valid: "accent",
  failed: "warning",
  needs_rerun: "warning",
};

interface RunStatusBadgeProps {
  status: RunStatus;
}

export function RunStatusBadge({ status }: RunStatusBadgeProps) {
  return <Badge tone={STATUS_TONE[status]}>{fa.runs.status[status]}</Badge>;
}
