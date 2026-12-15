import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { GateOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { WebApp } from "../../telegram/sdk";
import { useMainButton } from "../../telegram/useMainButton";
import { getGate } from "./api";

interface GatePageProps {
  channelUrl: GateOut["channel_url"];
}

export function GatePage({ channelUrl }: GatePageProps) {
  const queryClient = useQueryClient();
  const [notYet, setNotYet] = useState(false);

  const recheck = useMutation({
    mutationFn: () => getGate(true),
    onSuccess(data) {
      queryClient.setQueryData(["gate"], data);
      if (data.member) {
        setNotYet(false);
        haptic.success();
      } else {
        setNotYet(true);
        haptic.error();
      }
    },
    onError() {
      haptic.error();
    },
  });

  useMainButton(
    fa.gate.joined,
    () => {
      if (!recheck.isPending) {
        recheck.mutate();
      }
    },
    { enabled: !recheck.isPending, loading: recheck.isPending },
  );

  const handleOpenChannel = () => {
    if (channelUrl) {
      WebApp.openTelegramLink(channelUrl);
    }
  };

  return (
    <main className="flex min-h-screen flex-col items-center justify-center px-6 text-center">
      <h1 className="text-xl font-bold text-text">{fa.gate.title}</h1>
      <p className="mt-3 text-sm text-hint">{fa.gate.body}</p>
      <button
        type="button"
        onClick={handleOpenChannel}
        className="mt-6 text-base font-medium text-link"
      >
        {fa.gate.openChannel}
      </button>
      {notYet ? <p className="mt-4 text-sm text-destructive">{fa.gate.notYet}</p> : null}
    </main>
  );
}
