const START_PARAM = /^s_([A-Z2-7]{12})$/;

/** `s_<token>` from a deep link's start parameter. */
export function tokenFromStartParam(value: string | null | undefined): string | null {
  return START_PARAM.exec(value ?? "")?.[1] ?? null;
}

/** `inv_<token>`: a team invite opened with a `startapp` link. */
export function inviteFromStartParam(value: string | null | undefined): string | null {
  return /^inv_([A-Za-z0-9_-]{32})$/.exec(value ?? "")?.[1] ?? null;
}

/** What a printed label holds: `https://t.me/<bot>?startapp=s_<token>`. */
export function tokenFromQrText(text: string): string | null {
  const match = /^https:\/\/t\.me\/\w+\?startapp=([^&#]+)$/.exec(text.trim());
  return tokenFromStartParam(match?.[1]);
}
