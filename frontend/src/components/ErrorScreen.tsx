import { useMainButton } from "../telegram/useMainButton";

interface ErrorScreenProps {
  message: string;
  actionText: string;
  onAction: () => void;
}

export function ErrorScreen({ message, actionText, onAction }: ErrorScreenProps) {
  useMainButton(actionText, onAction, { enabled: true, loading: false });

  return (
    <main className="flex min-h-screen flex-col items-center justify-center px-6 text-center">
      <p className="text-base text-text">{message}</p>
    </main>
  );
}
