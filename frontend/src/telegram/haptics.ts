import { WebApp } from "./sdk";

function isSupported(): boolean {
  return WebApp.isVersionAtLeast("6.1");
}

export const haptic = {
  tap(): void {
    if (isSupported()) {
      WebApp.HapticFeedback.impactOccurred("light");
    }
  },
  success(): void {
    if (isSupported()) {
      WebApp.HapticFeedback.notificationOccurred("success");
    }
  },
  error(): void {
    if (isSupported()) {
      WebApp.HapticFeedback.notificationOccurred("error");
    }
  },
};
