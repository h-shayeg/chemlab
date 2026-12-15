interface EmptyStateProps {
  message: string;
}

export function EmptyState({ message }: EmptyStateProps) {
  return <p className="px-4 py-8 text-center text-sm text-hint">{message}</p>;
}
