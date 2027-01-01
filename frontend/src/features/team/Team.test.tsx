import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
import { confirm } from "../../telegram/confirm";
import { WebApp } from "../../telegram/sdk";
import { stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID as WS } from "../../test/renderRoute";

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

const ME = "01950000-0000-7000-8000-000000000001";
const OTHER = "01950000-0000-7000-8000-000000000009";
const TEAM = "آزمایشگاه شیمی";
const TOKEN = "A".repeat(32);

const member = (id: string, name: string, role: string) => ({
  user_id: id,
  first_name: name,
  last_name: null,
  username: null,
  role,
});

const members = (mine: string, theirs = "member") => ({
  status: 200,
  body: { items: [member(ME, "Hadi", mine), member(OTHER, "Sara", theirs)], limit: 30 },
});

const lastButton = () => mainButton.calls.at(-1);

describe("team", () => {
  beforeEach(() => {
    clearToken();
    mainButton.calls.length = 0;
    vi.clearAllMocks();
    window.localStorage.clear();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("switches workspace from the list", async () => {
    stubFetch({
      [`GET /api/v1/w/${WS}/projects`]: { status: 200, body: { items: [], next_cursor: null } },
    });
    const { router, session } = await renderRoute("/", { kind: "team" });

    fireEvent.click(screen.getByRole("button", { name: fa.team.switch(TEAM) }));
    await screen.findByRole("heading", { name: fa.team.workspaces });
    fireEvent.click(screen.getByRole("button", { name: new RegExp(TEAM) }));

    expect(session.selectWorkspace).toHaveBeenCalledWith(WS);
    await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  });

  it("creates a team and opens its members", async () => {
    const stub = stubFetch({
      "POST /api/v1/workspaces": {
        status: 201,
        body: { id: WS, name: "گروه", kind: "team", role: "owner" },
      },
      [`GET /api/v1/w/${WS}/members`]: members("owner"),
      [`GET /api/v1/w/${WS}/invites`]: { status: 200, body: [] },
    });
    const { router, session } = await renderRoute("/workspaces/new", { kind: "team" });

    fireEvent.change(screen.getByLabelText(fa.team.name), { target: { value: " گروه " } });
    await act(async () => lastButton()?.click());

    await waitFor(() => expect(router.state.location.pathname).toBe("/team"));
    expect(stub.calls[0]?.body).toEqual({ name: "گروه" });
    expect(session.refreshWorkspaces).toHaveBeenCalled();
    expect(session.selectWorkspace).toHaveBeenCalledWith(WS);
  });

  it("says when no more teams can be made", async () => {
    stubFetch({
      "POST /api/v1/workspaces": {
        status: 403,
        body: { error: { code: "QUOTA_EXCEEDED", message: "x" } },
      },
    });
    await renderRoute("/workspaces/new");

    fireEvent.change(screen.getByLabelText(fa.team.name), { target: { value: "a" } });
    await act(async () => lastButton()?.click());

    expect((await screen.findByRole("alert")).textContent).toBe(fa.team.tooManyTeams);
  });

  it("shows a viewer the members with no controls", async () => {
    stubFetch({ [`GET /api/v1/w/${WS}/members`]: members("viewer") });
    await renderRoute("/team", { kind: "team", role: "viewer" });

    const row = await screen.findByRole("button", { name: /Sara/ });
    expect((row as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByText(fa.team.inviteTitle)).toBeNull();
    expect(screen.getByRole("button", { name: fa.team.leave })).toBeTruthy();
    expect(mainButton.calls).toHaveLength(0);
  });

  it("lets the owner change a role and remove someone", async () => {
    const stub = stubFetch({
      [`GET /api/v1/w/${WS}/members`]: members("owner"),
      [`GET /api/v1/w/${WS}/invites`]: { status: 200, body: [] },
      [`PATCH /api/v1/w/${WS}/members/${OTHER}`]: { status: 204 },
      [`DELETE /api/v1/w/${WS}/members/${OTHER}`]: { status: 204 },
    });
    await renderRoute("/team", { kind: "team" });

    fireEvent.click(await screen.findByRole("button", { name: /Sara/ }));
    const admin = screen.getAllByRole("button", { name: fa.team.roles.admin })[0];
    await act(async () => fireEvent.click(admin as HTMLElement));
    await act(async () => fireEvent.click(screen.getByRole("button", { name: fa.team.remove })));

    const patch = stub.calls.find((call) => call.method === "PATCH");
    expect(patch?.body).toEqual({ role: "admin" });
    expect(confirm).toHaveBeenCalledWith(fa.team.confirmRemove("Sara"));
    expect(stub.calls.some((call) => call.method === "DELETE")).toBe(true);
    expect(screen.queryByRole("button", { name: fa.team.leave })).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("does not offer an admin controls over another admin", async () => {
    stubFetch({
      [`GET /api/v1/w/${WS}/members`]: members("admin", "admin"),
      [`GET /api/v1/w/${WS}/invites`]: { status: 200, body: [] },
    });
    await renderRoute("/team", { kind: "team", role: "admin" });

    const row = await screen.findByRole("button", { name: /Sara/ });
    expect((row as HTMLButtonElement).disabled).toBe(true);
    // Only the owner can invite an admin.
    expect(screen.queryByRole("button", { name: fa.team.roles.admin })).toBeNull();
  });

  it("makes an invite link and shares it", async () => {
    const link = `https://t.me/TestLabBot?start=inv_${TOKEN}`;
    const stub = stubFetch({
      [`GET /api/v1/w/${WS}/members`]: members("owner"),
      [`GET /api/v1/w/${WS}/invites`]: { status: 200, body: [] },
      [`POST /api/v1/w/${WS}/invites`]: {
        status: 201,
        body: { id: OTHER, role: "viewer", expires_at: "2027-01-08T00:00:00Z", link },
      },
    });
    await renderRoute("/team", { kind: "team" });

    fireEvent.click(await screen.findByRole("button", { name: fa.team.roles.viewer }));
    await act(async () => lastButton()?.click());
    await screen.findByText(link.replace("https://", ""));
    await waitFor(() => expect(lastButton()?.text).toBe(fa.team.sendLink));
    act(() => lastButton()?.click());

    expect(stub.calls.find((call) => call.method === "POST")?.body).toEqual({ role: "viewer" });
    const [url] = vi.mocked(WebApp.openTelegramLink).mock.calls[0] ?? [""];
    expect(new URL(url).searchParams.get("url")).toBe(link);
  });

  it("joins a team from an invite", async () => {
    const stub = stubFetch({
      "POST /api/v1/invites/preview": {
        status: 200,
        body: {
          workspace_name: "گروه",
          role: "member",
          inviter_name: "Sara",
          already_member: false,
        },
      },
      "POST /api/v1/invites/accept": {
        status: 200,
        body: { id: OTHER, name: "گروه", kind: "team", role: "member" },
      },
      [`GET /api/v1/w/${WS}/projects`]: { status: 200, body: { items: [], next_cursor: null } },
    });
    const { router, session } = await renderRoute(`/join/${TOKEN}`);

    await screen.findByText(fa.team.joinTitle("گروه"));
    expect(screen.getByText(fa.team.invitedBy("Sara"))).toBeTruthy();
    expect(stub.calls.some((call) => call.url.pathname.endsWith("/accept"))).toBe(false);
    await act(async () => lastButton()?.click());

    await waitFor(() => expect(router.state.location.pathname).toBe("/"));
    expect(session.refreshWorkspaces).toHaveBeenCalled();
    expect(session.selectWorkspace).toHaveBeenCalledWith(OTHER);
  });

  it("explains a used or expired invite", async () => {
    stubFetch({
      "POST /api/v1/invites/preview": {
        status: 404,
        body: { error: { code: "NOT_FOUND", message: "x" } },
      },
    });
    await renderRoute(`/join/${TOKEN}`);

    expect(await screen.findByText(fa.team.invalid)).toBeTruthy();
    expect(mainButton.calls).toHaveLength(0);
  });
});
