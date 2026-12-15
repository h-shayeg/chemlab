import { vi } from "vitest";

export interface StubResponse {
  status: number;
  body?: unknown;
}

export type RouteHandler =
  StubResponse | ((req: RecordedRequest) => StubResponse | Promise<StubResponse>);

export interface RecordedRequest {
  request: Request;
  method: string;
  url: URL;
  headers: Headers;
  body: unknown;
}

export interface FetchStub {
  calls: RecordedRequest[];
}

export function stubFetch(routes: Record<string, RouteHandler>): FetchStub {
  const calls: RecordedRequest[] = [];

  const mockFetch = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const request = input instanceof Request ? input : new Request(input, init);
      const url = new URL(request.url);
      const rawBody =
        request.method !== "GET" && request.method !== "HEAD" ? await request.clone().text() : "";
      let parsedBody: unknown;
      if (rawBody.length > 0) {
        try {
          parsedBody = JSON.parse(rawBody) as unknown;
        } catch {
          parsedBody = rawBody;
        }
      }

      const recorded: RecordedRequest = {
        request,
        method: request.method.toUpperCase(),
        url,
        headers: new Headers(request.headers),
        body: parsedBody,
      };
      calls.push(recorded);

      const key = `${recorded.method} ${url.pathname}`;
      const handler = routes[key];
      if (!handler) {
        return new Response(
          JSON.stringify({
            error: { code: "NOT_FOUND", message: `Unstubbed route: ${key}` },
          }),
          { status: 404, headers: { "Content-Type": "application/json" } },
        );
      }

      const res = typeof handler === "function" ? await handler(recorded) : handler;
      const headers = new Headers();
      let payload: string | null = null;
      if (res.body !== undefined) {
        headers.set("Content-Type", "application/json");
        payload = JSON.stringify(res.body);
      }
      return new Response(payload, { status: res.status, headers });
    },
  );

  vi.stubGlobal("fetch", mockFetch);
  return { calls };
}
