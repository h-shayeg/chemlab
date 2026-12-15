import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createFakeWebApp, type FakeWebApp } from "../test/fakeWebApp";
import { isInsideTelegram } from "./sdk";

const mockWebApp: FakeWebApp = vi.hoisted(() => ({}) as FakeWebApp);

vi.mock("@twa-dev/sdk", () => ({
  default: mockWebApp,
}));

describe("sdk", () => {
  beforeEach(() => {
    Object.assign(mockWebApp, createFakeWebApp());
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("inside_telegram_when_init_data_present", () => {
    mockWebApp.initData = "query_id=test&user=%7B%7D";

    expect(isInsideTelegram()).toBe(true);
  });

  it("outside_telegram_without_init_data_or_dev_value", () => {
    mockWebApp.initData = "";
    vi.stubEnv("VITE_DEV_INIT_DATA", "");

    expect(isInsideTelegram()).toBe(false);
  });
});
