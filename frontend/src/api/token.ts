import { signIn } from "./auth";

const REFRESH_BUFFER_MS = 60_000;

interface TokenState {
  token: string;
  expiresAt: number;
}

let tokenState: TokenState | null = null;
let inFlight: Promise<string> | null = null;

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

export async function getValidToken(): Promise<string> {
  if (tokenState !== null && tokenState.expiresAt - Date.now() > REFRESH_BUFFER_MS) {
    return tokenState.token;
  }
  if (inFlight !== null) {
    return inFlight;
  }
  const tracked: Promise<string> = signIn()
    .then((auth) => auth.access_token)
    .finally(() => {
      if (inFlight === tracked) {
        inFlight = null;
      }
    });
  inFlight = tracked;
  return tracked;
}
