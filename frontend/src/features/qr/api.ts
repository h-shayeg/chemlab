import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client";
import { unwrap } from "../../api/errors";

export function qrTargetQuery(token: string) {
  return queryOptions({
    queryKey: ["qr", "target", token] as const,
    queryFn: async () => {
      const res = await api.GET("/qr/{qr_token}", { params: { path: { qr_token: token } } });
      return unwrap(res);
    },
  });
}

export function qrImageQuery(ws: string, sampleId: string) {
  return queryOptions({
    queryKey: ["qr", "image", ws, sampleId] as const,
    queryFn: async (): Promise<string> => {
      const res = await api.GET("/w/{ws}/samples/{sample_id}/qr", {
        params: { path: { ws, sample_id: sampleId } },
        parseAs: "text",
      });
      return unwrap(res) as string;
    },
  });
}

/** The link lives 10 minutes, so it is renewed while the section stays open. */
export function labelLinkQuery(ws: string, sampleId: string) {
  return queryOptions({
    queryKey: ["qr", "label", ws, sampleId] as const,
    queryFn: async () => {
      const res = await api.GET("/w/{ws}/samples/{sample_id}/label-link", {
        params: { path: { ws, sample_id: sampleId } },
      });
      return unwrap(res);
    },
    staleTime: 0,
    refetchInterval: 5 * 60 * 1000,
  });
}
