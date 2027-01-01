import { zodResolver } from "@hookform/resolvers/zod";
import { useCallback, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router";
import { z } from "zod";
import { api } from "../../api/client";
import { ApiError, unwrap } from "../../api/errors";
import { Field } from "../../components/Field";
import { fa } from "../../i18n/fa";
import { applyServerErrors } from "../../lib/forms";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";

const teamSchema = z.object({
  name: z.string().trim().min(1, fa.team.nameRequired).max(64),
});

type TeamValues = z.infer<typeof teamSchema>;

export function NewTeamPage() {
  useBackButton();
  const navigate = useNavigate();
  const { selectWorkspace, refreshWorkspaces } = useSession();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isValid, isSubmitting },
  } = useForm<TeamValues>({
    resolver: zodResolver(teamSchema),
    mode: "onChange",
    defaultValues: { name: "" },
  });

  const onSubmit = useCallback(
    async (values: TeamValues) => {
      setFormError(null);
      try {
        const team = unwrap(await api.POST("/workspaces", { body: values }));
        // The team exists now; a failed refresh must not invite a second one.
        await refreshWorkspaces().catch(() => {});
        selectWorkspace(team.id);
        haptic.success();
        void navigate("/team", { replace: true });
      } catch (error) {
        haptic.error();
        if (error instanceof ApiError && error.code === "QUOTA_EXCEEDED") {
          setFormError(fa.team.tooManyTeams);
        } else if (!applyServerErrors(error, setError)) {
          setFormError(fa.common.saveFailed);
        }
      }
    },
    [navigate, refreshWorkspaces, selectWorkspace, setError],
  );

  const onCreate = useCallback(() => {
    void handleSubmit(onSubmit)();
  }, [handleSubmit, onSubmit]);
  useMainButton(fa.team.create, onCreate, {
    enabled: isValid && !isSubmitting,
    loading: isSubmitting,
  });

  return (
    <main className="space-y-4 px-4 py-6 text-start">
      <header className="space-y-2">
        <h1 className="text-xl font-bold text-text">{fa.team.newTeam}</h1>
        <p className="text-sm text-hint">{fa.team.newTeamHint}</p>
      </header>
      {formError ? (
        <p role="alert" className="rounded-xl bg-destructive/15 px-3 py-2 text-sm text-destructive">
          {formError}
        </p>
      ) : null}
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          onCreate();
        }}
      >
        <Field
          label={fa.team.name}
          error={errors.name?.message}
          maxLength={64}
          {...register("name")}
        />
      </form>
    </main>
  );
}
