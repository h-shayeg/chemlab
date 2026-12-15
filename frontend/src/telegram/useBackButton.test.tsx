import { act, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createFakeWebApp, type FakeWebApp } from "../test/fakeWebApp";
import { useBackButton } from "./useBackButton";

const mockWebApp: FakeWebApp = vi.hoisted(() => ({}) as FakeWebApp);

vi.mock("./sdk", () => ({
  WebApp: mockWebApp,
}));

function LocationDisplay() {
  const location = useLocation();
  return <div data-testid="location">{location.pathname}</div>;
}

function SubPage() {
  useBackButton();
  return <LocationDisplay />;
}

describe("useBackButton", () => {
  beforeEach(() => {
    Object.assign(mockWebApp, createFakeWebApp());
  });

  it("shows_back_button_on_mount", () => {
    render(
      <MemoryRouter initialEntries={["/", "/x"]} initialIndex={1}>
        <SubPage />
      </MemoryRouter>,
    );

    expect(mockWebApp.BackButton.show).toHaveBeenCalledTimes(1);
  });

  it("click_goes_back", () => {
    render(
      <MemoryRouter initialEntries={["/", "/x"]} initialIndex={1}>
        <Routes>
          <Route path="/" element={<LocationDisplay />} />
          <Route path="/x" element={<SubPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByTestId("location")).toHaveTextContent("/x");
    const handler = mockWebApp.BackButton.onClick.mock.calls[0]?.[0];
    expect(handler).toBeTypeOf("function");

    act(() => {
      handler?.();
    });

    expect(screen.getByTestId("location")).toHaveTextContent("/");
  });

  it("hides_back_button_on_unmount", () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={["/", "/x"]} initialIndex={1}>
        <SubPage />
      </MemoryRouter>,
    );
    const handler = mockWebApp.BackButton.onClick.mock.calls[0]?.[0];

    unmount();

    expect(mockWebApp.BackButton.offClick).toHaveBeenCalledWith(handler);
    expect(mockWebApp.BackButton.hide).toHaveBeenCalledTimes(1);
  });
});
