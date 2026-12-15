import { fa } from "../../i18n/fa";

export function OutsideTelegram() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-bg px-6 py-10 text-text">
      <section className="w-full max-w-sm rounded-2xl bg-secondary-bg p-6 text-center">
        <p className="text-sm font-medium text-accent">{fa.appName}</p>
        <h1 className="mt-2 text-xl font-bold text-text">{fa.outside.title}</h1>
        <p className="mt-3 text-sm leading-relaxed text-hint">{fa.outside.body}</p>
      </section>
    </main>
  );
}
