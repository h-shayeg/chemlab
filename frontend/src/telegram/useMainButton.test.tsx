import { renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createFakeWebApp, type FakeWebApp } from "../test/fakeWebApp";
import { useMainButton } from "./useMainButton";

const mockWebApp: FakeWebApp = vi.hoisted(() => ({}) as FakeWebApp);

vi.mock("./sdk", () => ({
  WebApp: mockWebApp,
}));

describe("useMainButton", () => {
  beforeEach(() => {
    Object.assign(mockWebApp, createFakeWebApp());
  });

  it("shows_button_with_text_on_mount", () => {
    renderHook(() => useMainButton("ذخیره", vi.fn()));

    expect(mockWebApp.MainButton.setText).toHaveBeenCalledWith("ذخیره");
    expect(mockWebApp.MainButton.show).toHaveBeenCalledTimes(1);
  });

  it("hides_button_on_unmount", () => {
    const { unmount } = renderHook(() => useMainButton("ذخیره", vi.fn()));
    unmount();

    expect(mockWebApp.MainButton.hide).toHaveBeenCalledTimes(1);
  });

  it("removes_click_handler_on_unmount", () => {
    const { unmount } = renderHook(() => useMainButton("ذخیره", vi.fn()));
    const registered = mockWebApp.MainButton.onClick.mock.calls[0]?.[0];

    unmount();

    expect(registered).toBeTypeOf("function");
    expect(mockWebApp.MainButton.offClick).toHaveBeenCalledWith(registered);
  });

  it("click_calls_latest_handler", () => {
    const first = vi.fn();
    const second = vi.fn();
    const { rerender } = renderHook(({ onClick }) => useMainButton("ذخیره", onClick), {
      initialProps: { onClick: first },
    });

    rerender({ onClick: second });

    expect(mockWebApp.MainButton.onClick).toHaveBeenCalledTimes(1);
    const handler = mockWebApp.MainButton.onClick.mock.calls[0]?.[0];
    expect(handler).toBeTypeOf("function");
    handler?.();

    expect(first).not.toHaveBeenCalled();
    expect(second).toHaveBeenCalledTimes(1);
  });

  it("disables_when_not_enabled", () => {
    renderHook(() => useMainButton("ذخیره", vi.fn(), { enabled: false }));

    expect(mockWebApp.MainButton.disable).toHaveBeenCalledTimes(1);
    expect(mockWebApp.MainButton.enable).not.toHaveBeenCalled();
  });

  it("shows_progress_when_loading", () => {
    renderHook(() => useMainButton("ذخیره", vi.fn(), { loading: true }));

    expect(mockWebApp.MainButton.showProgress).toHaveBeenCalledWith(false);
    expect(mockWebApp.MainButton.hideProgress).not.toHaveBeenCalled();
  });
});
