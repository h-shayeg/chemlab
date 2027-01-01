import { queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { type FetchResult, unwrap } from "../../api/errors";
import type { AssignableRole } from "../../api/types";

export const teamKeys = {
  members: (ws: string) => ["team", ws, "members"] as const,
  invites: (ws: string) => ["team", ws, "invites"] as const,
};

/** For answers with no body (204): throws the server's error, otherwise nothing. */
function done(result: FetchResult<unknown>): void {
  if (result.error !== undefined || !result.response.ok) {
    unwrap(result);
  }
}

export function membersQuery(ws: string) {
  return queryOptions({
    queryKey: teamKeys.members(ws),
    queryFn: async () => unwrap(await api.GET("/w/{ws}/members", { params: { path: { ws } } })),
  });
}

export function invitesQuery(ws: string) {
  return queryOptions({
    queryKey: teamKeys.invites(ws),
    queryFn: async () => unwrap(await api.GET("/w/{ws}/invites", { params: { path: { ws } } })),
  });
}

export function joinQuery(token: string) {
  return queryOptions({
    queryKey: ["join", token] as const,
    queryFn: async () => unwrap(await api.POST("/invites/preview", { body: { token } })),
    staleTime: 0,
  });
}

export function useChangeRole(ws: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ userId, role }: { userId: string; role: AssignableRole }) =>
      done(
        await api.PATCH("/w/{ws}/members/{user_id}", {
          params: { path: { ws, user_id: userId } },
          body: { role },
        }),
      ),
    // A new role can also cancel the links that person made.
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["team", ws] }),
  });
}

export function useRemoveMember(ws: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (userId: string) =>
      done(
        await api.DELETE("/w/{ws}/members/{user_id}", {
          params: { path: { ws, user_id: userId } },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["team", ws] }),
  });
}

export function useCreateInvite(ws: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (role: AssignableRole) =>
      unwrap(await api.POST("/w/{ws}/invites", { params: { path: { ws } }, body: { role } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: teamKeys.invites(ws) }),
  });
}

export function useRevokeInvite(ws: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (inviteId: string) =>
      done(
        await api.DELETE("/w/{ws}/invites/{invite_id}", {
          params: { path: { ws, invite_id: inviteId } },
        }),
      ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: teamKeys.invites(ws) }),
  });
}
