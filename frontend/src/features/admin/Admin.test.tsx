import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { shouldSave } from "../../api/offlineCache";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
import { confirm } from "../../telegram/confirm";
import { stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";

const mainButton = vi.hoisted(() => ({ calls: [] as Array<{ text: string; click: () => void }> }));

vi.mock("../../telegram/useMainButton", () => ({
  useMainButton: vi.fn((text: string, click: () => void) => {
    mainButton.calls.push({ text, click });
  }),
}));
vi.mock("../../telegram/useBackButton", () => ({ useBackButton: vi.fn() }));
vi.mock("../../telegram/confirm", () => ({ confirm: vi.fn(async () => true) }));
vi.mock("../../telegram/sdk", async () => {
  const { createFakeWebApp } = await import("../../test/fakeWebApp");
  return { WebApp: createFakeWebApp() };
});

const MIB = 1024 * 1024;
const USER_ID = "01950000-0000-7000-8000-0000000000aa";
const WS_ID = "01950000-0000-7000-8000-0000000000bb";

const USER = {
  id: USER_ID,
  telegram_id: 555,
  username: "bob_lab",
  first_name: "Bob",
  last_name: null,
  is_platform_admin: false,
  is_blocked: false,
  created_at: "2027-01-01T10:00:00Z",
  last_seen_at: null,
};

const STATS = {
  users: 12,
  new_users_7d: 3,
  active_users_7d: 5,
  blocked_users: 0,
  teams: 1,
  projects: 4,
  samples: 9,
  runs: 20,
  storage_used_bytes: 5 * MIB,
};

const DETAIL = {
  user: USER,
  invited_count: 2,
  workspaces: [
    {
      id: WS_ID,
      name: "آزمایشگاه من",
      kind: "personal",
      role: "owner",
      storage_used_bytes: MIB,
      member_count: 1,
      storage_quota_bytes: 500 * MIB,
      storage_quota_override_bytes: null,
      channel_gate_exempt: false,
    },
  ],
};

const SETTINGS = {
  storage_quota_bytes: 500 * MIB,
  team_members_max: 30,
  teams_per_user_max: 3,
  channel_gate_required: true,
  channel_configured: false,
};

const ok = (body: unknown) => ({ status: 200, body });
const USERS_ROUTE = "GET /api/v1/admin/users";

function clickMainButton() {
  mainButton.calls.at(-1)?.click();
}

describe("admin_panel", () => {
  beforeEach(() => {
    clearToken();
    mainButton.calls.length = 0;
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("is not offered to an ordinary user on the projects page", async () => {
    stubFetch({
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/projects`]: ok({ items: [], next_cursor: null }),
    });
    await renderRoute("/");

    expect(screen.queryByRole("button", { name: fa.admin.open })).toBeNull();
  });

  it("opens from the projects page for an admin", async () => {
    stubFetch({
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/projects`]: ok({ items: [], next_cursor: null }),
      "GET /api/v1/admin/stats": ok(STATS),
      [USERS_ROUTE]: ok({ items: [], next_cursor: null }),
    });
    const { router } = await renderRoute("/", { admin: true });

    fireEvent.click(screen.getByRole("button", { name: fa.admin.open }));

    expect(await screen.findByText(fa.admin.noUsers)).toBeTruthy();
    expect(router.state.location.pathname).toBe("/admin");
  });

  it("shows the totals and opens a user from the search", async () => {
    const stub = stubFetch({
      "GET /api/v1/admin/stats": ok(STATS),
      [USERS_ROUTE]: ok({ items: [USER], next_cursor: null }),
      [`GET /api/v1/admin/users/${USER_ID}`]: ok(DETAIL),
    });
    const { router } = await renderRoute("/admin");

    expect(await screen.findByText("۱۲")).toBeTruthy();
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "bob" } });
    await waitFor(() => {
      expect(stub.calls.some((call) => call.url.searchParams.get("q") === "bob")).toBe(true);
    });
    fireEvent.click(await screen.findByRole("button", { name: /Bob/ }));

    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/admin/users/${USER_ID}`);
    });
  });

  it("tells a non-admin that the page is not theirs", async () => {
    stubFetch({
      "GET /api/v1/admin/stats": {
        status: 403,
        body: { error: { code: "FORBIDDEN", message: "Platform admin only" } },
      },
    });
    await renderRoute("/admin");

    expect(await screen.findByText(fa.admin.forbidden)).toBeTruthy();
  });

  it("blocks a user after asking", async () => {
    const stub = stubFetch({
      [`GET /api/v1/admin/users/${USER_ID}`]: ok(DETAIL),
      [`PUT /api/v1/admin/users/${USER_ID}/blocked`]: { status: 204 },
    });
    await renderRoute(`/admin/users/${USER_ID}`);

    fireEvent.click(await screen.findByRole("button", { name: fa.admin.block }));

    await waitFor(() => {
      expect(stub.calls.find((call) => call.method === "PUT")?.body).toEqual({ blocked: true });
    });
    // A 204 answer is a success, not a failure.
    await waitFor(() => {
      expect(stub.calls.filter((call) => call.method === "GET").length).toBe(2);
    });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(confirm).toHaveBeenCalledWith(fa.admin.confirmBlock("Bob"));
  });

  it("does nothing when the block question is declined", async () => {
    const stub = stubFetch({ [`GET /api/v1/admin/users/${USER_ID}`]: ok(DETAIL) });
    vi.mocked(confirm).mockResolvedValueOnce(false);
    await renderRoute(`/admin/users/${USER_ID}`);

    fireEvent.click(await screen.findByRole("button", { name: fa.admin.block }));

    await waitFor(() => expect(confirm).toHaveBeenCalled());
    expect(stub.calls.some((call) => call.method === "PUT")).toBe(false);
  });

  it("saves a workspace quota typed with Persian digits", async () => {
    const stub = stubFetch({
      [`GET /api/v1/admin/users/${USER_ID}`]: ok(DETAIL),
      [`PUT /api/v1/admin/workspaces/${WS_ID}/limits`]: { status: 204 },
    });
    await renderRoute(`/admin/users/${USER_ID}`);

    fireEvent.change(await screen.findByLabelText(fa.admin.quota), { target: { value: "۲۰۴۸" } });
    fireEvent.click(screen.getByRole("button", { name: fa.admin.skipGate }));
    fireEvent.click(screen.getByRole("button", { name: fa.common.save }));

    expect(await screen.findByText(fa.admin.saved)).toBeTruthy();
    expect(stub.calls.find((call) => call.method === "PUT")?.body).toEqual({
      storage_quota_bytes: 2048 * MIB,
      channel_gate_exempt: true,
    });
  });

  it("saves the app settings and refuses a bad number", async () => {
    const stub = stubFetch({
      "GET /api/v1/admin/settings": ok(SETTINGS),
      "PUT /api/v1/admin/settings": { status: 204 },
    });
    await renderRoute("/admin/settings");
    const size = await screen.findByLabelText(fa.admin.teamSize);

    fireEvent.change(size, { target: { value: "0" } });
    clickMainButton();
    expect(await screen.findByText(fa.admin.badNumber(1, 1000))).toBeTruthy();
    expect(stub.calls.some((call) => call.method === "PUT")).toBe(false);

    fireEvent.change(size, { target: { value: "12" } });
    clickMainButton();

    expect(await screen.findByText(fa.admin.saved)).toBeTruthy();
    expect(stub.calls.find((call) => call.method === "PUT")?.body).toEqual({
      storage_quota_bytes: 500 * MIB,
      team_members_max: 12,
      teams_per_user_max: 3,
      channel_gate_required: true,
    });
  });

  it("is never saved on the device", async () => {
    stubFetch({ [`GET /api/v1/admin/users/${USER_ID}`]: ok(DETAIL) });
    const { queryClient } = await renderRoute(`/admin/users/${USER_ID}`);
    await screen.findByText("Bob");

    const saved = queryClient.getQueryCache().getAll().filter(shouldSave);

    expect(saved).toEqual([]);
  });
});
