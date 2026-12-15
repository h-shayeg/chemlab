import WebApp from "@twa-dev/sdk";

export { WebApp };

export function getInitData(): string {
  if (WebApp.initData) {
    return WebApp.initData;
  }
  if (import.meta.env.DEV) {
    return import.meta.env.VITE_DEV_INIT_DATA ?? "";
  }
  return "";
}

export function isInsideTelegram(): boolean {
  return getInitData() !== "";
}

function syncTheme(): void {
  document.documentElement.dataset.theme = WebApp.colorScheme;
}

export function initTelegram(): void {
  WebApp.ready();
  WebApp.expand();
  if (WebApp.isVersionAtLeast("7.7")) {
    WebApp.disableVerticalSwipes();
  }
  syncTheme();
  WebApp.onEvent("themeChanged", syncTheme);
}
