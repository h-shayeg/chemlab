/** Without progress for this long, the connection is taken to be dead. */
export const STALL_MS = 60_000;
/** After the last byte the store still has to write the object before it answers. */
export const RESPONSE_MS = 180_000;

export class PutError extends Error {
  /** 0 when no answer arrived (network drop, stall, abort). */
  readonly status: number;

  constructor(status: number) {
    super(`Upload failed (${status})`);
    this.name = "PutError";
    this.status = status;
  }
}

interface PutOptions {
  headers: Record<string, string>;
  signal: AbortSignal;
  onProgress: (sent: number) => void;
}

/** PUT with XHR, because `fetch` cannot report upload progress. */
export function putFile(url: string, body: Blob, options: PutOptions): Promise<void> {
  const { headers, signal, onProgress } = options;

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    let timer: ReturnType<typeof setTimeout> | undefined;

    const abort = () => xhr.abort();
    const watch = (ms: number) => {
      clearTimeout(timer);
      timer = setTimeout(abort, ms);
    };
    const finish = (status: number) => {
      clearTimeout(timer);
      signal.removeEventListener("abort", abort);
      window.removeEventListener("offline", abort);
      if (status >= 200 && status < 300) {
        resolve();
      } else {
        reject(new PutError(status));
      }
    };

    xhr.open("PUT", url);
    for (const [name, value] of Object.entries(headers)) {
      xhr.setRequestHeader(name, value);
    }
    xhr.upload.onprogress = (event) => {
      onProgress(event.loaded);
      watch(event.loaded >= body.size ? RESPONSE_MS : STALL_MS);
    };
    xhr.onload = () => finish(xhr.status);
    xhr.onerror = () => finish(0);
    xhr.onabort = () => finish(0);

    signal.addEventListener("abort", abort);
    window.addEventListener("offline", abort);
    watch(STALL_MS);
    xhr.send(body);
  });
}
