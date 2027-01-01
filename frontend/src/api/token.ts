import { signIn } from "./auth";
import type { AuthOut } from "./types";

const REFRESH_BUFFER_MS = 60_000;

interface TokenState {
  token: string;
  expiresAt: number;
}

let tokenState: TokenState | null = null;
let inFlight: Promise<AuthOut> | null = null;

export function setToken(token: string, expiresInSeconds: number): void {
  tokenState = {
    token,
    expiresAt: Date.now() + expiresInSeconds * 1000,
  };
}

export function clearToken(): void {
  tokenState = null;
  inFlight = null;
}

/** Signs in, or joins the sign-in that is already running. */
export function signInOnce(): Promise<AuthOut> {
  if (inFlight !== null) {
    return inFlight;
  }
  const tracked: Promise<AuthOut> = signIn().finally(() => {
    if (inFlight === tracked) {
      inFlight = null;
    }
  });
  inFlight = tracked;
  return tracked;
}

export async function getValidToken(): Promise<string> {
  if (tokenState !== null && tokenState.expiresAt - Date.now() > REFRESH_BUFFER_MS) {
    return tokenState.token;
  }
  return (await signInOnce()).access_token;
}
