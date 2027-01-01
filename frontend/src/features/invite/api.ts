import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { InviteOut } from "../../api/types";

export function inviteQuery() {
  return queryOptions({
    queryKey: ["invite"] as const,
    queryFn: async (): Promise<InviteOut> => unwrap(await api.GET("/me/invite")),
    // The count changes while the app is closed, so never show a cached one as fresh.
    staleTime: 0,
  });
}
