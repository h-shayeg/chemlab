import sdk from "@twa-dev/sdk";

// The package is CommonJS. Because this app is `"type": "module"`, Vite hands over the whole
// module object here, with the real WebApp one level down in `default`.
export const WebApp: typeof sdk = (sdk as typeof sdk & { default?: typeof sdk }).default ?? sdk;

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
