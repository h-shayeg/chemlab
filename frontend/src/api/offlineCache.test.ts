import { QueryClient } from "@tanstack/react-query";
import {
  persistQueryClientRestore,
  persistQueryClientSave,
} from "@tanstack/react-query-persist-client";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { isFromLastVisit, markRestored } from "../lib/lastVisit";
import { ApiError, loadFailed } from "./errors";
import { cacheOwner, offlineCache } from "./offlineCache";

const disk = new Map<string, string>();

vi.mock("idb-keyval", () => ({
  get: async (key: string) => disk.get(key),
  set: async (key: string, value: string) => {
    disk.set(key, value);
  },
  del: async (key: string) => {
    disk.delete(key);
  },
  keys: async () => [...disk.keys()],
}));

const initData = (id: number) =>
  new URLSearchParams({ user: JSON.stringify({ id }), hash: "x" }).toString();

function cacheFor(id: number) {
  const options = offlineCache(initData(id));
  if (!options) {
    throw new Error("expected a cache");
  }
  return options;
}

async function save(id: number, fill: (client: QueryClient) => void) {
  const queryClient = new QueryClient();
  fill(queryClient);
  await persistQueryClientSave({ ...cacheFor(id), queryClient });
  // The persister writes after a short pause.
  await vi.waitFor(() => expect(disk.has(`chemlab-cache:${id}`)).toBe(true), { timeout: 3000 });
}

async function restore(id: number) {
  const queryClient = new QueryClient();
  await persistQueryClientRestore({ ...cacheFor(id), queryClient });
  return queryClient;
}

beforeEach(() => {
  disk.clear();
});

describe("offline_cache", () => {
  it("reads_the_account_from_init_data", () => {
    expect(cacheOwner(initData(42))).toBe(42);
    expect(cacheOwner("")).toBeNull();
    expect(cacheOwner("user=not-json")).toBeNull();
    expect(offlineCache("hash=x")).toBeNull();
  });

  it("restores_data_for_the_same_account_only", async () => {
    await save(1, (client) => client.setQueryData(["projects", "ws"], { title: "mine" }));

    expect((await restore(1)).getQueryData(["projects", "ws"])).toEqual({ title: "mine" });

    const other = await restore(2);
    expect(other.getQueryData(["projects", "ws"])).toBeUndefined();
    // Opening with another account also removes what the first one left on the device.
    await vi.waitFor(() => expect(disk.has("chemlab-cache:1")).toBe(false));
  });

  it("leaves_out_what_must_not_come_back", async () => {
    await save(1, (client) => {
      client.setQueryData(["gate"], { member: false });
      client.setQueryData(["invite"], { code: "a" });
      client.setQueryData(["search", "ws", {}], { pages: [] });
      client.setQueryData(["qr", "label", "ws", "s"], { path: "/signed" });
      client.setQueryData(["qr", "image", "ws", "s"], "<svg/>");
      client.setQueryData(["projects", "ws"], [{ id: "temp-1" }, { id: "real" }]);
    });

    const restored = await restore(1);
    const saved = restored
      .getQueryCache()
      .getAll()
      .map((query) => query.queryKey.slice(0, 2).join("/"));
    expect(saved.sort()).toEqual(["projects/ws", "qr/image"]);
    expect(restored.getQueryData(["projects", "ws"])).toEqual([{ id: "real" }]);
  });

  it("tells_restored_data_from_data_loaded_now", async () => {
    await save(1, (client) => client.setQueryData(["samples", "ws"], 1, { updatedAt: 1000 }));
    const client = await restore(1);
    markRestored(client);

    const restored = client.getQueryState(["samples", "ws"]);
    expect(isFromLastVisit({ data: 1, dataUpdatedAt: restored?.dataUpdatedAt ?? 0 })).toBe(true);
    expect(isFromLastVisit({ data: 1, dataUpdatedAt: Date.now() })).toBe(false);
  });

  it("keeps_saved_data_on_screen_unless_the_server_refuses", () => {
    const offline = new TypeError("Failed to fetch");
    const gone = new ApiError(404, "NOT_FOUND", "gone");
    expect(loadFailed({ isError: true, data: 1, error: offline })).toBe(false);
    expect(loadFailed({ isError: true, data: 1, error: gone })).toBe(true);
    expect(loadFailed({ isError: true, data: undefined, error: offline })).toBe(true);
  });
});
