import type { createBrowserRouter } from "react-router";
import { WebApp } from "../../telegram/sdk";
import { inviteFromStartParam, tokenFromStartParam } from "./parse";

/** Opened from a scanned label or a team invite: go there, with home left behind for "back". */
export function openStartParam(router: ReturnType<typeof createBrowserRouter>): void {
  const param = WebApp.initDataUnsafe?.start_param;
  const token = tokenFromStartParam(param);
  if (token) {
    void router.navigate(`/qr/${token}`);
    return;
  }
  const invite = inviteFromStartParam(param);
  if (invite) {
    void router.navigate(`/join/${invite}`);
  }
}
