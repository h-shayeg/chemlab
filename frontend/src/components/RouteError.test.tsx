import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fa } from "../i18n/fa";
import { useMainButton } from "../telegram/useMainButton";
import { RouteError } from "./RouteError";

vi.mock("../telegram/useMainButton", () => ({
  useMainButton: vi.fn(),
}));

describe("route_error", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("retry_calls_on_retry", () => {
    const onRetry = vi.fn();

    render(<RouteError onRetry={onRetry} />);

    expect(screen.getByText(fa.common.pageLoadFailed)).toBeTruthy();

    const lastCall = vi.mocked(useMainButton).mock.calls.at(-1);
    expect(lastCall?.[0]).toBe(fa.common.retry);
    const onClick = lastCall?.[1];
    expect(onClick).toBeDefined();
    onClick?.();

    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});
