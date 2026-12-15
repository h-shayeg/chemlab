type BadgeTone = "neutral" | "accent" | "warning";

interface BadgeProps {
  children: string;
  tone?: BadgeTone | undefined;
}

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "bg-secondary-bg text-subtitle",
  accent: "bg-accent/15 text-accent",
  warning: "bg-destructive/15 text-destructive",
};

export function Badge({ children, tone = "neutral" }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${TONE_CLASSES[tone]}`}
    >
      {children}
    </span>
  );
}
