import type { ReactNode } from "react";

interface InfoRowProps {
  label: string;
  value: ReactNode;
}

export function InfoRow({ label, value }: InfoRowProps) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-secondary-bg px-4 py-3 last:border-b-0">
      <span className="text-sm text-subtitle">{label}</span>
      <span className="text-end text-sm font-medium text-text">{value}</span>
    </div>
  );
}
