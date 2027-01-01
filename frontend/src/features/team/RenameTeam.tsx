import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { useSession } from "../auth/hooks";

export function RenameTeam({ ws, name }: { ws: string; name: string }) {
  const id = useId();
  const [value, setValue] = useState(name);
  const { refreshWorkspaces } = useSession();
  const queryClient = useQueryClient();
  const rename = useMutation({
    mutationFn: async (next: string) => {
      unwrap(await api.PATCH("/w/{ws}", { params: { path: { ws } }, body: { name: next } }));
      await refreshWorkspaces();
    },
    onSuccess: () => {
      haptic.success();
      void queryClient.invalidateQueries({ queryKey: ["team", ws] });
    },
    onError: () => haptic.error(),
  });
  const next = value.trim();

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (next && next !== name) {
          rename.mutate(next);
        }
      }}
      className="space-y-1.5"
    >
      <label htmlFor={id} className="block text-sm font-medium text-section-header">
        {fa.team.rename}
      </label>
      <div className="flex gap-2">
        <input
          id={id}
          value={value}
          maxLength={64}
          onChange={(event) => setValue(event.target.value)}
          className="min-w-0 flex-1 rounded-xl bg-section-bg px-3 py-2.5 text-base text-text outline-none ring-1 ring-secondary-bg focus:ring-accent"
        />
        <button
          type="submit"
          disabled={!next || next === name || rename.isPending}
          className="shrink-0 rounded-xl bg-button px-4 text-sm font-medium text-button-text active:opacity-70 disabled:opacity-50"
        >
          {fa.common.save}
        </button>
      </div>
      {rename.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {fa.common.actionFailed}
        </p>
      ) : null}
    </form>
  );
}
