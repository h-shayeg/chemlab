import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { clearToken } from "../../api/token";
import { fa } from "../../i18n/fa";
import { WebApp } from "../../telegram/sdk";
import { stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";

vi.mock("../../telegram/useMainButton", () => ({ useMainButton: vi.fn() }));
vi.mock("../../telegram/useBackButton", () => ({ useBackButton: vi.fn() }));
vi.mock("../../telegram/haptics", () => ({
  haptic: { tap: vi.fn(), success: vi.fn(), error: vi.fn() },
}));
vi.mock("../../telegram/sdk", async () => {
  const { createFakeWebApp } = await import("../../test/fakeWebApp");
  return { WebApp: createFakeWebApp() };
});

const TOKEN = "ABCDEF234567";

describe("qr_flow", () => {
  afterEach(() => {
    cleanup();
    clearToken();
    vi.clearAllMocks();
    vi.unstubAllGlobals();
    Object.assign(WebApp, { platform: "unknown" });
  });

  it("goes_from_a_code_to_its_sample", async () => {
    stubFetch({
      [`GET /api/v1/qr/${TOKEN}`]: {
        status: 200,
        body: { workspace_id: TEST_WORKSPACE_ID, sample_id: "s1" },
      },
    });

    const { router } = await renderRoute(`/qr/${TOKEN}`);

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/s/s1");
    });
  });

  it("says_so_when_the_sample_is_not_yours", async () => {
    stubFetch({});

    await renderRoute(`/qr/${TOKEN}`);

    expect(await screen.findByText(fa.qr.notFound)).toBeTruthy();
  });

  it("scans_only_on_phones_and_rejects_foreign_codes", async () => {
    stubFetch({});
    await renderRoute("/");
    expect(screen.queryByText(fa.qr.scan)).toBeNull();
    cleanup();

    Object.assign(WebApp, { platform: "android" });
    const { router } = await renderRoute("/");
    fireEvent.click(screen.getByText(fa.qr.scan));
    const onScan = vi.mocked(WebApp.showScanQrPopup).mock.calls[0]?.[1];

    act(() => {
      onScan?.("https://example.com");
    });
    expect(screen.getByText(fa.qr.unknownCode)).toBeTruthy();

    act(() => {
      onScan?.(`https://t.me/chem_bot?startapp=s_${TOKEN}`);
    });
    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/qr/${TOKEN}`);
    });
  });
});
