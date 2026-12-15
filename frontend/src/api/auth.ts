import type { Middleware } from "openapi-fetch";
import { getInitData } from "../telegram/sdk";
import { api } from "./client";
import { unwrap } from "./errors";
import { getValidToken, setToken } from "./token";
import type { AuthOut } from "./types";

export async function signIn(): Promise<AuthOut> {
  const result = await api.POST("/auth/telegram", {
    body: { init_data: getInitData() },
  });
  const data = unwrap(result);
  setToken(data.access_token, data.expires_in);
  return data;
}

export const authMiddleware: Required<Pick<Middleware, "onRequest">> = {
  async onRequest({ request, schemaPath }) {
    if (
      schemaPath === "/auth/telegram" ||
      new URL(request.url).pathname.endsWith("/auth/telegram")
    ) {
      return request;
    }
    const token = await getValidToken();
    request.headers.set("Authorization", `Bearer ${token}`);
    return request;
  },
};
