import {
  type InfiniteData,
  infiniteQueryOptions,
  queryOptions,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { PageProjectOut, ProjectIn, ProjectOut, ProjectPatch } from "../../api/types";

export type ProjectStatus = ProjectOut["status"];

export const projectKeys = {
  all: (ws: string) => ["projects", ws] as const,
  list: (ws: string, status: ProjectStatus) => ["projects", ws, "list", status] as const,
  detail: (ws: string, id: string) => ["projects", ws, "detail", id] as const,
};

export function projectListQuery(ws: string, status: ProjectStatus) {
  return infiniteQueryOptions({
    queryKey: projectKeys.list(ws, status),
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const query: { status: ProjectStatus; limit: number; cursor?: string } = {
        status,
        limit: 20,
      };
      if (pageParam !== undefined) {
        query.cursor = pageParam;
      }
      const res = await api.GET("/w/{ws}/projects", {
        params: { path: { ws }, query },
      });
      return unwrap(res);
    },
    getNextPageParam: (last: PageProjectOut) => last.next_cursor ?? undefined,
  });
}

export function projectQuery(ws: string, id: string) {
  return queryOptions({
    queryKey: projectKeys.detail(ws, id),
    queryFn: async () => {
      const res = await api.GET("/w/{ws}/projects/{project_id}", {
        params: { path: { ws, project_id: id } },
      });
      return unwrap(res);
    },
  });
}

export function useCreateProject(ws: string) {
  const queryClient = useQueryClient();
  const listKey = projectKeys.list(ws, "active");

  return useMutation({
    mutationFn: async (body: ProjectIn): Promise<ProjectOut> => {
      const res = await api.POST("/w/{ws}/projects", {
        params: { path: { ws } },
        body,
      });
      return unwrap(res);
    },
    onMutate: async (input) => {
      await queryClient.cancelQueries({ queryKey: listKey });
      const previous =
        queryClient.getQueryData<InfiniteData<PageProjectOut, string | undefined>>(listKey);
      const now = new Date().toISOString();
      const temp: ProjectOut = {
        id: `temp-${crypto.randomUUID()}`,
        title: input.title,
        description: input.description ?? null,
        status: "active",
        created_by: "",
        created_at: now,
        updated_at: now,
      };
      queryClient.setQueryData<InfiniteData<PageProjectOut, string | undefined>>(
        listKey,
        (current) => {
          if (!current) {
            return {
              pages: [{ items: [temp], next_cursor: null }],
              pageParams: [undefined],
            };
          }
          const [first, ...rest] = current.pages;
          const nextFirst: PageProjectOut = first
            ? { ...first, items: [temp, ...first.items] }
            : { items: [temp], next_cursor: null };
          return { ...current, pages: [nextFirst, ...rest] };
        },
      );
      return { previous };
    },
    onError: (_error, _variables, context) => {
      if (context?.previous !== undefined) {
        queryClient.setQueryData(listKey, context.previous);
      } else {
        queryClient.removeQueries({ queryKey: listKey, exact: true });
      }
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: projectKeys.all(ws) });
    },
  });
}

export function useUpdateProject(ws: string, id: string) {
  const queryClient = useQueryClient();
  const detailKey = projectKeys.detail(ws, id);

  return useMutation({
    mutationFn: async (body: ProjectPatch): Promise<ProjectOut> => {
      const res = await api.PATCH("/w/{ws}/projects/{project_id}", {
        params: { path: { ws, project_id: id } },
        body,
      });
      return unwrap(res);
    },
    onMutate: async (patch) => {
      await queryClient.cancelQueries({ queryKey: detailKey });
      const previous = queryClient.getQueryData<ProjectOut>(detailKey);
      if (previous) {
        queryClient.setQueryData<ProjectOut>(detailKey, {
          ...previous,
          title: patch.title ?? previous.title,
          description: patch.description !== undefined ? patch.description : previous.description,
          status: patch.status ?? previous.status,
        });
      }
      return { previous };
    },
    onError: (_error, _variables, context) => {
      if (context?.previous !== undefined) {
        queryClient.setQueryData(detailKey, context.previous);
      }
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: projectKeys.all(ws) });
    },
  });
}

export function useDeleteProject(ws: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (id: string): Promise<void> => {
      const res = await api.DELETE("/w/{ws}/projects/{project_id}", {
        params: { path: { ws, project_id: id } },
      });
      if (res.response.status === 204 && res.error === undefined) {
        unwrap({ ...res, data: null });
        return;
      }
      unwrap(res);
    },
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: projectKeys.detail(ws, id), exact: true });
      void queryClient.invalidateQueries({ queryKey: projectKeys.all(ws) });
    },
  });
}
