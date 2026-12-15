import { describe, expect, it } from "vitest";
import { ApiError, unwrap } from "./errors";

describe("errors", () => {
  it("unwrap_throws_api_error_with_status_and_code", () => {
    const response = new Response(null, { status: 403 });
    let caught: unknown;

    try {
      unwrap({
        error: {
          error: {
            code: "GATE_REQUIRED",
            message: "Join required",
            channel_url: "https://t.me/chemlab",
          },
        },
        response,
      });
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiError);
    if (caught instanceof ApiError) {
      expect(caught.status).toBe(403);
      expect(caught.code).toBe("GATE_REQUIRED");
      expect(caught.message).toBe("Join required");
      expect(caught.channelUrl).toBe("https://t.me/chemlab");
    }
  });
});
