import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { unwrapEmpty } from "../../api/errors";
import type { AppSettings } from "../../api/types";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { MIB, settingsQuery } from "./api";
import { NumberInput, Toggle } from "./Controls";
import { AdminError, parseWhole } from "./common";

const NUMBERS = [
  { key: "quota", label: fa.admin.defaultQuota, min: 0, max: 10 * 1024 * 1024 },
  { key: "teamSize", label: fa.admin.teamSize, min: 1, max: 1000 },
  { key: "teamsPerUser", label: fa.admin.teamsPerUser, min: 0, max: 100 },
] as const;

type NumberKey = (typeof NUMBERS)[number]["key"];

export function AdminSettingsPage() {
  useBackButton();
  const query = useQuery(settingsQuery());

  if (query.isPending) {
    return <ScreenSkeleton />;
  }
  if (!query.data) {
    return (
      <AdminError
        error={query.error}
        onRetry={() => {
          void query.refetch();
        }}
      />
    );
  }
  return <Form settings={query.data} />;
}

function Form({ settings }: { settings: AppSettings }) {
  const [values, setValues] = useState<Record<NumberKey, string>>({
    quota: String(Math.round(settings.storage_quota_bytes / MIB)),
    teamSize: String(settings.team_members_max),
    teamsPerUser: String(settings.teams_per_user_max),
  });
  const [gate, setGate] = useState(settings.channel_gate_required);
  const [invalid, setInvalid] = useState<NumberKey[]>([]);
  const queryClient = useQueryClient();

  const save = useMutation({
    mutationFn: async (body: Omit<AppSettings, "channel_configured">) => {
      unwrapEmpty(await api.PUT("/admin/settings", { body }));
    },
    onSuccess: async () => {
      haptic.success();
      await queryClient.invalidateQueries({ queryKey: ["admin", "user"] });
    },
    onError: () => haptic.error(),
  });

  function submit() {
    const parsed = NUMBERS.map((field) => ({
      key: field.key,
      value: parseWhole(values[field.key], field.min, field.max),
    }));
    const wrong = parsed.filter((item) => item.value === null).map((item) => item.key);
    setInvalid(wrong);
    const [quota, teamSize, teamsPerUser] = parsed.map((item) => item.value);
    if (quota == null || teamSize == null || teamsPerUser == null) {
      haptic.error();
      return;
    }
    save.mutate({
      storage_quota_bytes: quota * MIB,
      team_members_max: teamSize,
      teams_per_user_max: teamsPerUser,
      channel_gate_required: gate,
    });
  }
  useMainButton(fa.common.save, submit, { enabled: !save.isPending, loading: save.isPending });

  return (
    <main className="space-y-4 px-4 py-6 text-start">
      <h1 className="text-xl font-bold text-text">{fa.admin.settings}</h1>
      {NUMBERS.map((field) => (
        <NumberInput
          key={field.key}
          label={field.label}
          value={values[field.key]}
          onChange={(value) => {
            setValues((current) => ({ ...current, [field.key]: value }));
            save.reset();
          }}
          error={invalid.includes(field.key) ? fa.admin.badNumber(field.min, field.max) : undefined}
        />
      ))}
      <div className="space-y-1.5">
        <Toggle
          label={fa.admin.gateRequired}
          pressed={gate}
          onChange={(value) => {
            haptic.tap();
            setGate(value);
            save.reset();
          }}
        />
        {settings.channel_configured ? null : (
          <p className="text-xs text-hint">{fa.admin.gateNotConfigured}</p>
        )}
      </div>
      <p className="text-xs text-hint">{fa.admin.delay}</p>
      <p aria-live="polite" className="text-sm text-text">
        {save.isSuccess ? fa.admin.saved : ""}
      </p>
      {save.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {fa.common.saveFailed}
        </p>
      ) : null}
    </main>
  );
}
