import type { NavigateFunction } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { goBackOr } from "./nav";

describe("nav", () => {
  it("goes_back_when_app_has_history", () => {
    const spy = vi.fn();
    goBackOr(spy as unknown as NavigateFunction, { key: "abc123" }, "/p/p1");
    expect(spy).toHaveBeenCalledWith(-1);
  });

  it("replaces_with_fallback_on_first_page", () => {
    const spy = vi.fn();
    goBackOr(spy as unknown as NavigateFunction, { key: "default" }, "/p/p1");
    expect(spy).toHaveBeenCalledWith("/p/p1", { replace: true });
  });
});
