import type { SampleStatus } from "../../api/types";
import { Badge } from "../../components/Badge";
import { fa } from "../../i18n/fa";

const STATUS_TONE: Record<SampleStatus, "neutral" | "accent" | "warning"> = {
  planned: "neutral",
  done: "accent",
  failed: "warning",
};

interface SampleStatusBadgeProps {
  status: SampleStatus;
}

export function SampleStatusBadge({ status }: SampleStatusBadgeProps) {
  return <Badge tone={STATUS_TONE[status]}>{fa.samples.status[status]}</Badge>;
}
