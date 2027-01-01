import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError } from "../../api/errors";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { WebApp } from "../../telegram/sdk";
import { labelLinkQuery, qrImageQuery } from "./api";

const ACTION = "rounded-lg px-3 py-2 text-sm font-medium text-accent active:opacity-70";

export function QrSection({ ws, sampleId, code }: { ws: string; sampleId: string; code: string }) {
  const [open, setOpen] = useState(false);

  return (
    <Section title={fa.qr.title}>
      {open ? (
        <QrBody ws={ws} sampleId={sampleId} code={code} />
      ) : (
        <button
          type="button"
          onClick={() => {
            haptic.tap();
            setOpen(true);
          }}
          className={`w-full ${ACTION}`}
        >
          {fa.qr.show}
        </button>
      )}
    </Section>
  );
}

function QrBody({ ws, sampleId, code }: { ws: string; sampleId: string; code: string }) {
  const image = useQuery(qrImageQuery(ws, sampleId));
  const label = useQuery(labelLinkQuery(ws, sampleId));
  const error = image.error ?? label.error;

  if (error) {
    const notConfigured = error instanceof ApiError && error.status === 503;
    return (
      <div className="space-y-2 px-4 py-3 text-center">
        <p role="alert" className="text-sm text-subtitle">
          {notConfigured ? fa.qr.notConfigured : fa.common.actionFailed}
        </p>
        {notConfigured ? null : (
          <button
            type="button"
            onClick={() => {
              void image.refetch();
              void label.refetch();
            }}
            className={ACTION}
          >
            {fa.common.retry}
          </button>
        )}
      </div>
    );
  }

  const path = label.data?.path;

  return (
    <div className="flex flex-col items-center gap-2 px-4 py-3 text-center">
      {image.data ? (
        <img
          src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(image.data)}`}
          alt={fa.qr.imageAlt(code)}
          className="size-44 rounded-lg"
        />
      ) : (
        <div className="size-44 animate-pulse rounded-lg bg-secondary-bg" />
      )}
      <button
        type="button"
        disabled={path === undefined}
        onClick={() => {
          if (path !== undefined) {
            haptic.tap();
            // A Mini App's web view cannot print; the phone's browser can.
            WebApp.openLink(new URL(path, window.location.origin).toString());
          }
        }}
        className={`${ACTION} disabled:opacity-50`}
      >
        {fa.qr.print}
      </button>
      <p className="text-xs text-hint">{fa.qr.printHint}</p>
    </div>
  );
}
