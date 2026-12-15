import { WebApp } from "./sdk";

export function confirm(message: string): Promise<boolean> {
  if (WebApp.isVersionAtLeast("6.2")) {
    return new Promise((resolve) => {
      WebApp.showConfirm(message, (ok) => {
        resolve(ok);
      });
    });
  }
  if (import.meta.env.DEV) {
    return Promise.resolve(window.confirm(message));
  }
  return Promise.resolve(false);
}
