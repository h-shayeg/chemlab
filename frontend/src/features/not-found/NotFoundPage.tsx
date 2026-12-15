import { fa } from "../../i18n/fa";
import { useBackButton } from "../../telegram/useBackButton";

export function NotFoundPage() {
  useBackButton();

  return (
    <main className="flex min-h-screen items-center justify-center px-6 py-10 text-center">
      <h1 className="text-lg font-semibold text-hint">{fa.notFound.title}</h1>
    </main>
  );
}
