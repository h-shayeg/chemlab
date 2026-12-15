import type { ReactNode } from "react";

interface ListItemProps {
  title: ReactNode;
  subtitle?: string | null | undefined;
  trailing?: ReactNode;
  onClick?: (() => void) | undefined;
  onPrefetch?: (() => void) | undefined;
  disabled?: boolean | undefined;
}

export function ListItem({
  title,
  subtitle,
  trailing,
  onClick,
  onPrefetch,
  disabled = false,
}: ListItemProps) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      onPointerDown={disabled ? undefined : onPrefetch}
      className="flex w-full items-center justify-between gap-3 border-b border-secondary-bg px-4 py-3 text-start transition-opacity last:border-b-0 active:opacity-70 disabled:opacity-60"
    >
      <span className="min-w-0 flex-1">
        <span className="block truncate text-base font-medium text-text">{title}</span>
        {subtitle ? (
          <span className="mt-0.5 block truncate text-sm text-hint">{subtitle}</span>
        ) : null}
      </span>
      {trailing ? <span className="shrink-0">{trailing}</span> : null}
    </button>
  );
}
