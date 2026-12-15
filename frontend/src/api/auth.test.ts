import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getGate } from "../features/gate/api";
import { stubFetch } from "../test/fetchStub";
import { signIn } from "./auth";
import { clearToken } from "./token";

vi.mock("../telegram/sdk", () => ({
  getInitData: () => "init-data-x",
}));

function authBody(accessToken = "tok-1", expiresIn = 3600) {
  return {
    access_token: accessToken,
    token_type: "bearer",
    expires_in: expiresIn,
    user: {
      id: "01950000-0000-7000-8000-000000000001",
      telegram_id: 12345,
      username: "hadi",
      first_name: "Hadi",
      is_platform_admin: false,
    },
    workspaces: [
      {
        id: "01950000-0000-7000-8000-000000000002",
        name: "Lab One",
        kind: "personal",
        role: "owner",
      },
    ],
  };
}

describe("auth", () => {
  beforeEach(() => {
    clearToken();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("sign_in_posts_init_data", async () => {
    const stub = stubFetch({
      "POST /api/v1/auth/telegram": { status: 200, body: authBody("tok-1") },
    });

    const data = await signIn();

    expect(data.access_token).toBe("tok-1");
    expect(stub.calls).toHaveLength(1);
    expect(stub.calls[0]?.body).toEqual({ init_data: "init-data-x" });
  });

  it("sign_in_keeps_token_in_memory", async () => {
    const stub = stubFetch({
      "POST /api/v1/auth/telegram": { status: 200, body: authBody("tok-mem") },
      "GET /api/v1/me/gate": {
        status: 200,
        body: { member: true, channel_url: "https://t.me/chemlab" },
      },
    });

    await signIn();
    await getGate(false);

    const posts = stub.calls.filter((call) => call.method === "POST");
    const gets = stub.calls.filter((call) => call.method === "GET");
    expect(posts).toHaveLength(1);
    expect(gets).toHaveLength(1);
    expect(gets[0]?.headers.get("authorization")).toBe("Bearer tok-mem");
  });

  it("auth_request_has_no_bearer_header", async () => {
    const stub = stubFetch({
      "POST /api/v1/auth/telegram": { status: 200, body: authBody("tok-1") },
    });

    await signIn();

    expect(stub.calls[0]?.headers.get("authorization")).toBeNull();
  });

  it("expired_token_signs_in_again_before_request", async () => {
    let signInCalls = 0;
    const stub = stubFetch({
      "POST /api/v1/auth/telegram": () => {
        signInCalls += 1;
        return {
          status: 200,
          body: signInCalls === 1 ? authBody("tok-short", 30) : authBody("tok-fresh", 3600),
        };
      },
      "GET /api/v1/me/gate": {
        status: 200,
        body: { member: true, channel_url: "https://t.me/chemlab" },
      },
    });

    await signIn();
    await getGate(false);

    const posts = stub.calls.filter((call) => call.method === "POST");
    const gets = stub.calls.filter((call) => call.method === "GET");
    expect(posts).toHaveLength(2);
    expect(gets[0]?.headers.get("authorization")).toBe("Bearer tok-fresh");
  });

  it("parallel_requests_share_one_sign_in", async () => {
    const stub = stubFetch({
      "POST /api/v1/auth/telegram": async () => {
        await new Promise((resolve) => setTimeout(resolve, 10));
        return { status: 200, body: authBody("tok-shared") };
      },
      "GET /api/v1/me/gate": {
        status: 200,
        body: { member: true, channel_url: "https://t.me/chemlab" },
      },
    });

    await Promise.all([getGate(false), getGate(false)]);

    const posts = stub.calls.filter((call) => call.method === "POST");
    const gets = stub.calls.filter((call) => call.method === "GET");
    expect(posts).toHaveLength(1);
    expect(gets).toHaveLength(2);
    expect(gets[0]?.headers.get("authorization")).toBe("Bearer tok-shared");
    expect(gets[1]?.headers.get("authorization")).toBe("Bearer tok-shared");
  });
});
