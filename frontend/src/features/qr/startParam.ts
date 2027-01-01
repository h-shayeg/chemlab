import type { createBrowserRouter } from "react-router";
import { WebApp } from "../../telegram/sdk";
import { tokenFromStartParam } from "./parse";

/** Opened from a scanned label: go to that sample, with the home page left behind for "back". */
export function openStartParam(router: ReturnType<typeof createBrowserRouter>): void {
  const token = tokenFromStartParam(WebApp.initDataUnsafe?.start_param);
  if (token) {
    void router.navigate(`/qr/${token}`);
  }
}
