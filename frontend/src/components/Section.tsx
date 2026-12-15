import type { ReactNode } from "react";

interface SectionProps {
  title?: string | undefined;
  children: ReactNode;
  className?: string | undefined;
}

export function Section({ title, children, className }: SectionProps) {
  return (
    <section className={className}>
      {title ? (
        <h2 className="mb-2 px-1 text-xs font-medium text-section-header">{title}</h2>
      ) : null}
      <div className="overflow-hidden rounded-xl bg-section-bg">{children}</div>
    </section>
  );
}
