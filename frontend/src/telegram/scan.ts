import { WebApp } from "./sdk";

// Desktop and web clients have no scanner, although they report a new enough version.
const PHONES = new Set(["android", "android_x", "ios"]);

export function canScanQr(): boolean {
  return PHONES.has(WebApp.platform) && WebApp.isVersionAtLeast("6.4");
}

/** Reads one code, then closes the scanner. */
export function scanQr(text: string, onResult: (value: string) => void): void {
  WebApp.showScanQrPopup({ text }, (value) => {
    onResult(value);
    return true;
  });
}
