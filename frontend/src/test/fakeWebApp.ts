import { vi } from "vitest";

export interface FakeWebApp {
  initData: string;
  platform: string;
  colorScheme: "light" | "dark";
  ready: ReturnType<typeof vi.fn>;
  expand: ReturnType<typeof vi.fn>;
  disableVerticalSwipes: ReturnType<typeof vi.fn>;
  isVersionAtLeast: ReturnType<typeof vi.fn<(version: string) => boolean>>;
  onEvent: ReturnType<typeof vi.fn>;
  openTelegramLink: ReturnType<typeof vi.fn<(url: string) => void>>;
  openLink: ReturnType<typeof vi.fn<(url: string) => void>>;
  downloadFile: ReturnType<typeof vi.fn<(params: { url: string; file_name: string }) => void>>;
  enableClosingConfirmation: ReturnType<typeof vi.fn>;
  disableClosingConfirmation: ReturnType<typeof vi.fn>;
  showConfirm: ReturnType<
    typeof vi.fn<(message: string, callback?: (ok: boolean) => void) => void>
  >;
  showScanQrPopup: ReturnType<
    typeof vi.fn<(params: { text?: string }, callback?: (value: string) => boolean) => void>
  >;
  MainButton: {
    setText: ReturnType<typeof vi.fn>;
    show: ReturnType<typeof vi.fn>;
    hide: ReturnType<typeof vi.fn>;
    enable: ReturnType<typeof vi.fn>;
    disable: ReturnType<typeof vi.fn>;
    showProgress: ReturnType<typeof vi.fn>;
    hideProgress: ReturnType<typeof vi.fn>;
    onClick: ReturnType<typeof vi.fn<(cb: () => void) => void>>;
    offClick: ReturnType<typeof vi.fn<(cb: () => void) => void>>;
  };
  BackButton: {
    show: ReturnType<typeof vi.fn>;
    hide: ReturnType<typeof vi.fn>;
    onClick: ReturnType<typeof vi.fn<(cb: () => void) => void>>;
    offClick: ReturnType<typeof vi.fn<(cb: () => void) => void>>;
  };
  HapticFeedback: {
    impactOccurred: ReturnType<typeof vi.fn>;
    notificationOccurred: ReturnType<typeof vi.fn>;
  };
}

export function createFakeWebApp(): FakeWebApp {
  return {
    initData: "",
    platform: "unknown",
    colorScheme: "light",
    ready: vi.fn(),
    expand: vi.fn(),
    disableVerticalSwipes: vi.fn(),
    isVersionAtLeast: vi.fn<(version: string) => boolean>(() => true),
    onEvent: vi.fn(),
    openTelegramLink: vi.fn<(url: string) => void>(),
    openLink: vi.fn<(url: string) => void>(),
    downloadFile: vi.fn<(params: { url: string; file_name: string }) => void>(),
    enableClosingConfirmation: vi.fn(),
    disableClosingConfirmation: vi.fn(),
    showConfirm: vi.fn<(message: string, callback?: (ok: boolean) => void) => void>(),
    showScanQrPopup:
      vi.fn<(params: { text?: string }, callback?: (value: string) => boolean) => void>(),
    MainButton: {
      setText: vi.fn(),
      show: vi.fn(),
      hide: vi.fn(),
      enable: vi.fn(),
      disable: vi.fn(),
      showProgress: vi.fn(),
      hideProgress: vi.fn(),
      onClick: vi.fn<(cb: () => void) => void>(),
      offClick: vi.fn<(cb: () => void) => void>(),
    },
    BackButton: {
      show: vi.fn(),
      hide: vi.fn(),
      onClick: vi.fn<(cb: () => void) => void>(),
      offClick: vi.fn<(cb: () => void) => void>(),
    },
    HapticFeedback: {
      impactOccurred: vi.fn(),
      notificationOccurred: vi.fn(),
    },
  };
}
