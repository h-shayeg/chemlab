import createClient from "openapi-fetch";
import { authMiddleware } from "./auth";
import type { paths } from "./schema";

type StripApiPrefix<P> = {
  [K in keyof P as K extends `/api/v1${infer Rest}` ? Rest : K]: P[K];
};

const baseUrl = new URL("/api/v1", window.location.origin).toString();

export const api = createClient<StripApiPrefix<paths>>({
  baseUrl,
  fetch: (request) => globalThis.fetch(request),
});

api.use({
  onRequest(params) {
    return authMiddleware.onRequest(params);
  },
});
