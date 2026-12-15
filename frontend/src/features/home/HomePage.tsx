import { fa } from "../../i18n/fa";

export function HomePage() {
  return (
    <main className="px-4 py-6 text-start">
      <h1 className="text-xl font-bold text-text">{fa.home.title}</h1>
      <p className="mt-4 rounded-xl bg-secondary-bg p-4 text-sm text-hint">{fa.home.empty}</p>
    </main>
  );
}
