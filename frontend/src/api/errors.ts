export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: unknown;
    channel_url?: string;
  };
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;
  readonly channelUrl: string | undefined;

  constructor(
    status: number,
    code: string,
    message: string,
    options?: { details?: unknown; channelUrl?: string },
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = options?.details;
    this.channelUrl = options?.channelUrl;
  }
}

function isErrorEnvelope(value: unknown): value is ErrorEnvelope {
  if (typeof value !== "object" || value === null || !("error" in value)) {
    return false;
  }
  const inner = (value as { error: unknown }).error;
  return (
    typeof inner === "object" &&
    inner !== null &&
    "code" in inner &&
    typeof (inner as { code: unknown }).code === "string" &&
    "message" in inner &&
    typeof (inner as { message: unknown }).message === "string"
  );
}

export interface FetchResult<T> {
  data?: T | undefined;
  error?: unknown;
  response: Response;
}

export function unwrap<T>(result: FetchResult<T>): T {
  if (result.error !== undefined || !result.response.ok) {
    const status = result.response.status;
    if (isErrorEnvelope(result.error)) {
      const { code, message, details, channel_url: channelUrl } = result.error.error;
      throw new ApiError(status, code, message, { details, channelUrl });
    }
    throw new ApiError(status, "UNKNOWN_ERROR", result.response.statusText || `HTTP ${status}`);
  }
  if (result.data === undefined) {
    throw new ApiError(result.response.status, "EMPTY_RESPONSE", "Empty response body");
  }
  return result.data;
}

/** For answers with no body (204): throws the server's error, otherwise nothing. */
export function unwrapEmpty(result: FetchResult<unknown>): void {
  if (result.error !== undefined || !result.response.ok) {
    unwrap(result);
  }
}

/** The server said this account may not see the thing, so a saved copy must not stay on screen. */
export function isRefused(error: unknown): boolean {
  return error instanceof ApiError && [401, 403, 404, 410].includes(error.status);
}

/**
 * Whether a screen has nothing it may show. Data already there, possibly saved on the device,
 * stays on screen when only the refresh failed.
 */
export function loadFailed(query: { isError: boolean; data: unknown; error: unknown }): boolean {
  return query.isError && (query.data === undefined || isRefused(query.error));
}
