import { vi } from "vitest";

/** Each upload attempt lands here; the test decides how it ends. */
export class FakeXhr {
  static sent: FakeXhr[] = [];
  url = "";
  headers: Record<string, string> = {};
  status = 0;
  upload: { onprogress: ((event: { loaded: number }) => void) | null } = { onprogress: null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onabort: (() => void) | null = null;

  open(_method: string, url: string) {
    this.url = url;
  }
  setRequestHeader(name: string, value: string) {
    this.headers[name] = value;
  }
  send() {
    FakeXhr.sent.push(this);
  }
  abort() {
    this.onabort?.();
  }
  progress(loaded: number) {
    this.upload.onprogress?.({ loaded });
  }
  respond(status: number) {
    this.status = status;
    this.onload?.();
  }
  drop() {
    this.onerror?.();
  }
}

export function stubXhr(): typeof FakeXhr {
  FakeXhr.sent = [];
  vi.stubGlobal("XMLHttpRequest", FakeXhr);
  return FakeXhr;
}
