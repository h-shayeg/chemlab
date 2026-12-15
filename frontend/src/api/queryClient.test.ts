import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "./errors";
import { createQueryClient } from "./queryClient";
import { clearToken } from "./token";

describe("queryClient", () => {
  beforeEach(() => {
    clearToken();
  });

  it("no_retry_for_4xx", async () => {
    const client = createQueryClient();
    const queryFn = vi.fn().mockRejectedValue(new ApiError(400, "BAD_REQUEST", "bad"));

    await expect(
      client.fetchQuery({ queryKey: ["test-4xx"], queryFn, retryDelay: 0 }),
    ).rejects.toBeInstanceOf(ApiError);

    expect(queryFn).toHaveBeenCalledTimes(1);
  });

  it("retries_5xx", async () => {
    const client = createQueryClient();
    const queryFn = vi.fn().mockRejectedValue(new ApiError(503, "UNAVAILABLE", "down"));

    await expect(
      client.fetchQuery({ queryKey: ["test-5xx"], queryFn, retryDelay: 0 }),
    ).rejects.toBeInstanceOf(ApiError);

    expect(queryFn).toHaveBeenCalledTimes(3);
  });
});
