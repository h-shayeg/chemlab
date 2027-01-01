import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearToken, setToken } from "../../api/token";
import { WebApp } from "../../telegram/sdk";
import { type FakeXhr, stubXhr } from "../../test/fakeXhr";
import { stubFetch } from "../../test/fetchStub";
import { STALL_MS } from "./putFile";
import {
  addUploads,
  cancelUpload,
  getUploads,
  RETRY_DELAYS_MS,
  resetUploads,
  retryUpload,
  safeName,
} from "./uploadStore";

vi.mock("../../telegram/sdk", async () => {
  const { createFakeWebApp } = await import("../../test/fakeWebApp");
  return { WebApp: createFakeWebApp(), getInitData: () => "" };
});

const PRESIGN = "POST /api/v1/w/w1/files/presign";
const CONFIRM = "POST /api/v1/w/w1/files/f1/confirm";
const DELETE = "DELETE /api/v1/w/w1/files/f1";
const presigned = {
  status: 201,
  body: {
    file_id: "f1",
    upload_url: "https://store.test/put",
    headers: { "Content-Type": "text/plain" },
    expires_in: 900,
  },
};
const onChange = vi.fn(async () => {});

function stub(confirm: number[] = [200]) {
  const answers = [...confirm];
  return stubFetch({
    [PRESIGN]: presigned,
    [CONFIRM]: () => {
      const status = answers.shift() ?? 200;
      return {
        status,
        body: status === 200 ? { id: "f1" } : { error: { code: "CONFLICT", message: "no" } },
      };
    },
    [DELETE]: { status: 204 },
  });
}

const add = (content = "hello") =>
  addUploads(
    "w1",
    { sampleId: "s1" },
    [new File([content], "a.txt", { type: "text/plain" })],
    onChange,
  );

const tick = (ms = 0) => vi.advanceTimersByTimeAsync(ms);
const count = (calls: { method: string; url: URL }[], key: string) =>
  calls.filter((c) => `${c.method} ${c.url.pathname}` === key).length;

async function attempt(xhrs: typeof FakeXhr, index: number): Promise<FakeXhr> {
  await vi.waitFor(() => expect(xhrs.sent.length).toBeGreaterThan(index));
  return xhrs.sent[index] as FakeXhr;
}

describe("upload_store", () => {
  let xhrs: typeof FakeXhr;

  beforeEach(() => {
    vi.useFakeTimers();
    setToken("tok", 3600);
    xhrs = stubXhr();
    onChange.mockClear();
  });

  afterEach(() => {
    resetUploads();
    clearToken();
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("presigns_puts_and_confirms", async () => {
    const { calls } = stub();
    add();
    const xhr = await attempt(xhrs, 0);
    expect(xhr.url).toBe("https://store.test/put");
    expect(xhr.headers).toEqual({ "Content-Type": "text/plain" });
    expect(WebApp.enableClosingConfirmation).toHaveBeenCalled();
    xhr.progress(2);
    expect(getUploads()[0]).toMatchObject({ phase: "uploading", sent: 2 });
    xhr.respond(200);
    await tick();
    await vi.waitFor(() => expect(getUploads()).toEqual([]));
    expect(count(calls, CONFIRM)).toBe(1);
    expect(onChange).toHaveBeenCalled();
    expect(WebApp.disableClosingConfirmation).toHaveBeenCalled();
    expect(calls[0]?.body).toEqual({
      original_name: "a.txt",
      content_type: "text/plain",
      size_bytes: 5,
      kind: "raw",
      sample_id: "s1",
    });
  });

  it("retries_after_a_network_drop_with_the_same_address", async () => {
    const { calls } = stub();
    add();
    (await attempt(xhrs, 0)).drop();
    await tick();
    expect(getUploads()[0]?.phase).toBe("retrying");
    await tick(RETRY_DELAYS_MS[0]);
    (await attempt(xhrs, 1)).respond(200);
    await vi.waitFor(() => expect(getUploads()).toEqual([]));
    expect(count(calls, PRESIGN)).toBe(1);
  });

  it("aborts_a_stalled_connection", async () => {
    stub();
    add();
    await attempt(xhrs, 0);
    await tick(STALL_MS);
    expect(getUploads()[0]?.phase).toBe("retrying");
  });

  it("waits_while_offline_and_resumes_when_online", async () => {
    stub();
    const online = vi.spyOn(navigator, "onLine", "get").mockReturnValue(true);
    add();
    await attempt(xhrs, 0);
    online.mockReturnValue(false);
    window.dispatchEvent(new Event("offline"));
    await tick(10 * 60_000);
    expect(getUploads()[0]?.phase).toBe("offline");
    expect(xhrs.sent).toHaveLength(1);
    online.mockReturnValue(true);
    window.dispatchEvent(new Event("online"));
    await attempt(xhrs, 1);
  });

  it("confirms_first_when_only_the_answer_was_lost", async () => {
    stub();
    add();
    const xhr = await attempt(xhrs, 0);
    xhr.progress(5);
    xhr.drop();
    await tick(RETRY_DELAYS_MS[0]);
    await vi.waitFor(() => expect(getUploads()).toEqual([]));
    expect(xhrs.sent).toHaveLength(1);
  });

  it("sends_again_when_the_store_does_not_have_the_file", async () => {
    stub([409, 200]);
    add();
    (await attempt(xhrs, 0)).respond(200);
    await tick(RETRY_DELAYS_MS[0]);
    (await attempt(xhrs, 1)).respond(200);
    await vi.waitFor(() => expect(getUploads()).toEqual([]));
  });

  it("gives_up_after_the_last_delay_and_can_be_retried", async () => {
    stub();
    add();
    for (let i = 0; i <= RETRY_DELAYS_MS.length; i++) {
      (await attempt(xhrs, i)).drop();
      await tick(RETRY_DELAYS_MS[i] ?? 0);
    }
    expect(getUploads()[0]).toMatchObject({ phase: "failed", failure: "network" });
    retryUpload(getUploads()[0]?.id ?? 0);
    await attempt(xhrs, RETRY_DELAYS_MS.length + 1);
  });

  it("does_not_retry_when_the_quota_is_full", async () => {
    stubFetch({
      [PRESIGN]: { status: 403, body: { error: { code: "QUOTA_EXCEEDED", message: "full" } } },
    });
    add();
    await vi.waitFor(() =>
      expect(getUploads()[0]).toMatchObject({ phase: "failed", failure: "quota" }),
    );
    expect(xhrs.sent).toHaveLength(0);
  });

  it("cancel_stops_the_upload_and_frees_the_reservation", async () => {
    const { calls } = stub();
    add();
    await attempt(xhrs, 0);
    cancelUpload(getUploads()[0]?.id ?? 0);
    await vi.waitFor(() => expect(count(calls, DELETE)).toBe(1));
    expect(getUploads()).toEqual([]);
    expect(count(calls, CONFIRM)).toBe(0);
  });

  it("cancel_while_confirming_does_not_start_again", async () => {
    let release = () => {};
    const { calls } = stubFetch({
      [PRESIGN]: presigned,
      [CONFIRM]: () =>
        new Promise((resolve) => {
          release = () => resolve({ status: 409, body: { error: { code: "C", message: "no" } } });
        }),
      [DELETE]: { status: 204 },
    });
    add();
    const xhr = await attempt(xhrs, 0);
    xhr.progress(5);
    xhr.drop();
    await tick(RETRY_DELAYS_MS[0]);
    await vi.waitFor(() => expect(count(calls, CONFIRM)).toBe(1));
    cancelUpload(getUploads()[0]?.id ?? 0);
    release();
    await tick(60_000);
    expect(count(calls, PRESIGN)).toBe(1);
    expect(xhrs.sent).toHaveLength(1);
  });

  it("refuses_an_empty_file", () => {
    stub();
    add("");
    expect(getUploads()[0]).toMatchObject({ phase: "failed", failure: "empty" });
  });

  it("shortens_long_names_and_keeps_the_extension", () => {
    const name = safeName(`${"a".repeat(300)}.csv`);
    expect(name).toHaveLength(255);
    expect(name.endsWith(".csv")).toBe(true);
    expect(safeName("a\nb.txt")).toBe("ab.txt");
  });
});
