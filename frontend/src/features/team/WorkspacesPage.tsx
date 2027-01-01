import { useCallback } from "react";
import { useNavigate } from "react-router";
import { ListItem } from "../../components/ListItem";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";

export function WorkspacesPage() {
  useBackButton();
  const navigate = useNavigate();
  const { workspaces, workspace, selectWorkspace } = useSession();

  const create = useCallback(() => {
    haptic.tap();
    void navigate("/workspaces/new");
  }, [navigate]);
  useMainButton(fa.team.newTeam, create, { enabled: true, loading: false });

  return (
    <main className="space-y-4 px-4 py-6 text-start">
      <h1 className="text-xl font-bold text-text">{fa.team.workspaces}</h1>
      <Section>
        {workspaces.map((item) => (
          <ListItem
            key={item.id}
            title={item.name}
            subtitle={
              item.kind === "team"
                ? `${fa.team.teamKind}، ${fa.team.roles[item.role]}`
                : fa.team.personal
            }
            trailing={
              item.id === workspace?.id ? (
                <span role="img" aria-label={fa.team.current} className="text-accent">
                  ✓
                </span>
              ) : undefined
            }
            onClick={() => {
              haptic.tap();
              selectWorkspace(item.id);
              void navigate("/", { replace: true });
            }}
          />
        ))}
      </Section>
    </main>
  );
}
