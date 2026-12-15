import { fa } from "../../i18n/fa";
import { useSession } from "../auth/hooks";

export function HomePage() {
  const { user, workspace } = useSession();
  const displayName = user.first_name || user.username || "";

  return (
    <main className="px-4 py-6 text-start">
      <h1 className="text-xl font-bold text-text">{fa.home.title}</h1>
      <p className="mt-2 text-base text-text">{fa.home.greeting(displayName)}</p>
      {workspace ? <p className="mt-1 text-sm text-hint">{workspace.name}</p> : null}
      <p className="mt-4 rounded-xl bg-secondary-bg p-4 text-sm text-hint">{fa.home.empty}</p>
    </main>
  );
}
