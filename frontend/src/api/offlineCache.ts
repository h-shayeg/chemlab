import { createAsyncStoragePersister } from "@tanstack/query-async-storage-persister";
import type { Query } from "@tanstack/react-query";
import type {
  PersistedClient,
  PersistQueryClientOptions,
} from "@tanstack/react-query-persist-client";
import { del, get, keys, set } from "idb-keyval";
import { isRefused } from "./errors";

export const CACHE_MAX_AGE_MS = 24 * 60 * 60 * 1000;
const KEY_PREFIX = "chemlab-cache:";
/** IndexedDB can hang in some webviews; the app must not wait for it. */
const READ_TIMEOUT_MS = 1500;

/** The Telegram account this launch belongs to, read from the data the server authenticates. */
export function cacheOwner(initData: string): number | null {
  try {
    const user: unknown = JSON.parse(new URLSearchParams(initData).get("user") ?? "null");
    const id = (user as { id?: unknown } | null)?.id;
    return typeof id === "number" && Number.isSafeInteger(id) ? id : null;
  } catch {
    return null;
  }
}

// Saving is a convenience: a device that refuses or breaks IndexedDB only loses the head start.
const storage = {
  async getItem(key: string): Promise<string | null> {
    const timeout = new Promise<null>((resolve) => setTimeout(resolve, READ_TIMEOUT_MS, null));
    try {
      return await Promise.race([get<string>(key).then((value) => value ?? null), timeout]);
    } catch {
      return null;
    }
  },
  async setItem(key: string, value: string): Promise<void> {
    try {
      await set(key, value);
    } catch {}
  },
  async removeItem(key: string): Promise<void> {
    try {
      await del(key);
    } catch {}
  },
};

/** Keeps one account's data on the device at a time. */
async function dropOtherAccounts(ownKey: string): Promise<void> {
  try {
    for (const key of await keys()) {
      if (typeof key === "string" && key.startsWith(KEY_PREFIX) && key !== ownKey) {
        await del(key);
      }
    }
  } catch {}
}

export function shouldSave(query: Query): boolean {
  const [scope, kind] = query.queryKey;
  // Other people's accounts have no business being stored on a phone.
  if (scope === "admin") {
    return false;
  }
  // Search results pile up, the invite count goes stale, these links expire within minutes
  // and a team invite's key holds its token.
  if (
    scope === "search" ||
    scope === "invite" ||
    scope === "join" ||
    (scope === "qr" && kind !== "image")
  ) {
    return false;
  }
  // A chart still being built has nothing worth keeping.
  if (
    scope === "preview" &&
    (query.state.data as { status?: string } | undefined)?.status !== "ready"
  ) {
    return false;
  }
  if (scope === "gate" && !(query.state.data as { member?: boolean } | undefined)?.member) {
    return false;
  }
  return query.state.data !== undefined && !isRefused(query.state.error);
}

/** A list item still waiting for the server; its request will not survive a restart. */
function isUnsaved(item: unknown): boolean {
  const id = (item as { id?: unknown } | null)?.id;
  return typeof id === "string" && id.startsWith("temp-");
}

export function serialize(client: PersistedClient): string {
  const queries = client.clientState.queries.map((query) => ({
    ...query,
    // A failed refresh is news about this visit, not about the data.
    state: {
      ...query.state,
      status: "success" as const,
      error: null,
      fetchStatus: "idle" as const,
      fetchMeta: null,
      fetchFailureCount: 0,
      fetchFailureReason: null,
    },
  }));
  return JSON.stringify(
    { ...client, clientState: { ...client.clientState, queries } },
    (_key, value: unknown) =>
      Array.isArray(value) ? value.filter((item) => !isUnsaved(item)) : value,
  );
}

/**
 * Where this account's query cache is kept between visits, or null when the account is unknown.
 * The key carries the account, so one account can never be shown what another one loaded.
 */
export function offlineCache(
  initData: string,
): Omit<PersistQueryClientOptions, "queryClient"> | null {
  const owner = cacheOwner(initData);
  if (owner === null) {
    return null;
  }
  const key = `${KEY_PREFIX}${owner}`;
  void dropOtherAccounts(key);
  return {
    persister: createAsyncStoragePersister({ storage, key, serialize }),
    maxAge: CACHE_MAX_AGE_MS,
    // A new release may read the data differently.
    buster: __APP_BUILD__,
    dehydrateOptions: {
      shouldDehydrateQuery: shouldSave,
      shouldDehydrateMutation: () => false,
    },
  };
}
