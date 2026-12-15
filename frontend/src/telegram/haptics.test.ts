import { beforeEach, describe, expect, it, vi } from "vitest";
import { createFakeWebApp, type FakeWebApp } from "../test/fakeWebApp";
import { haptic } from "./haptics";

const mockWebApp: FakeWebApp = vi.hoisted(() => ({}) as FakeWebApp);

vi.mock("./sdk", () => ({
  WebApp: mockWebApp,
}));

describe("haptics", () => {
  beforeEach(() => {
    Object.assign(mockWebApp, createFakeWebApp());
  });

  it("tap_uses_light_impact", () => {
    mockWebApp.isVersionAtLeast.mockReturnValue(true);

    haptic.tap();

    expect(mockWebApp.isVersionAtLeast).toHaveBeenCalledWith("6.1");
    expect(mockWebApp.HapticFeedback.impactOccurred).toHaveBeenCalledWith("light");
  });

  it("does_nothing_before_version_6_1", () => {
    mockWebApp.isVersionAtLeast.mockReturnValue(false);

    haptic.tap();
    haptic.success();
    haptic.error();

    expect(mockWebApp.HapticFeedback.impactOccurred).not.toHaveBeenCalled();
    expect(mockWebApp.HapticFeedback.notificationOccurred).not.toHaveBeenCalled();
  });
});
