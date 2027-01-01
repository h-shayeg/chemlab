import { WebApp } from "./sdk";

/** A Mini App's web view cannot save files by itself, so hand the link to Telegram. */
export function downloadFile(url: string, fileName: string): void {
  if (WebApp.isVersionAtLeast("8.0")) {
    WebApp.downloadFile({ url, file_name: fileName });
  } else {
    WebApp.openLink(url);
  }
}
