import { api } from "../../api/client";
import { unwrap } from "../../api/errors";
import type { GateOut } from "../../api/types";

export async function getGate(refresh: boolean): Promise<GateOut> {
  const result = await api.GET("/me/gate", {
    params: { query: { refresh } },
  });
  return unwrap(result);
}
