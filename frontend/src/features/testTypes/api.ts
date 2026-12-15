import { queryOptions, useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { TestTypeOut } from "../../api/types";

export const testTypeKeys = {
  all: ["test-types"] as const,
};

export function testTypesQuery() {
  return queryOptions({
    queryKey: testTypeKeys.all,
    queryFn: async (): Promise<TestTypeOut[]> => unwrap(await api.GET("/test-types")),
    staleTime: Number.POSITIVE_INFINITY,
  });
}

export function useTestTypeMap() {
  return useQuery({
    ...testTypesQuery(),
    select: (list: TestTypeOut[]) => new Map(list.map((t) => [t.code, t])),
  });
}
