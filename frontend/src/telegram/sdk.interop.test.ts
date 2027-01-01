import { describe, expect, it, vi } from "vitest";
import { isInsideTelegram } from "./sdk";

// The shape a Vite build really receives from the CommonJS package.
vi.mock("@twa-dev/sdk", () => ({
  default: { default: { initData: "query_id=test" } },
}));

describe("sdk_interop", () => {
  it("unwraps_the_commonjs_default_export", () => {
    expect(isInsideTelegram()).toBe(true);
  });
});
