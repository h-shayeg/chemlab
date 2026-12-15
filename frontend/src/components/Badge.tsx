interface BadgeProps {
  children: string;
  tone?: "neutral" | "warning" | undefined;
}

const TONE_CLASSES: Record<"neutral" | "warning", string> = {
  neutral: "bg-secondary-bg text-subtitle",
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
