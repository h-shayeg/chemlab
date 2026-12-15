import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { fa } from "./i18n/fa";
import { createFakeWebApp, type FakeWebApp } from "./test/fakeWebApp";

const mockWebApp: FakeWebApp = vi.hoisted(() => ({}) as FakeWebApp);

vi.mock("./telegram/sdk", () => ({
  WebApp: mockWebApp,
  getInitData: () => mockWebApp.initData,
  isInsideTelegram: () => mockWebApp.initData !== "",
  initTelegram: vi.fn(),
}));

describe("App", () => {
  beforeEach(() => {
    Object.assign(mockWebApp, createFakeWebApp());
  });

  it("outside_telegram_shows_message", () => {
    mockWebApp.initData = "";

    render(<App />);

    expect(screen.getByText(fa.outside.body)).toBeInTheDocument();
  });
});
