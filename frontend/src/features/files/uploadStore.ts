import { ApiError } from "../../api/errors";
import { clearToken } from "../../api/token";
import { haptic } from "../../telegram/haptics";
import { WebApp } from "../../telegram/sdk";
import { confirmFile, deleteFile, type FileTarget, presignFile, targetKey } from "./api";
import { PutError, putFile } from "./putFile";

// Uploads live outside React, so leaving the page does not stop them.

/** Waits between automatic attempts; after the last one the user has to press retry. */
export const RETRY_DELAYS_MS = [2_000, 5_000, 15_000, 30_000];
const URL_MARGIN_MS = 30_000;
const NAME_MAX = 255;

export type UploadFailure =
  "empty" | "tooLarge" | "quota" | "archived" | "notConfigured" | "network" | "other";

export interface UploadItem {
  id: number;
  ws: string;
  target: string;
  name: string;
  size: number;
  sent: number;
  phase: "queued" | "uploading" | "confirming" | "retrying" | "offline" | "failed";
  failure?: UploadFailure | undefined;
}

interface Slot {
  fileId: string;
  url: string;
  headers: Record<string, string>;
  expiresAt: number;
}

interface Job {
  id: number;
  ws: string;
  target: FileTarget;
  file: File;
  name: string;
  slot?: Slot | undefined;
  /** Every byte left the phone, so the object may already be stored. */
  sentAll: boolean;
  abort: AbortController;
  onChange: () => Promise<unknown>;
}

let items: readonly UploadItem[] = [];
const jobs = new Map<number, Job>();
const listeners = new Set<() => void>();
let nextId = 1;
let running = false;

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const getUploads = (): readonly UploadItem[] => items;

function setItems(next: readonly UploadItem[]): void {
  const wasBusy = items.some((item) => item.phase !== "failed");
  items = next;
  const busy = items.some((item) => item.phase !== "failed");
  // Ask before the Mini App is closed, which would kill the upload.
  if (busy !== wasBusy && WebApp.isVersionAtLeast("6.2")) {
    if (busy) {
      WebApp.enableClosingConfirmation();
    } else {
      WebApp.disableClosingConfirmation();
    }
  }
  for (const listener of listeners) {
    listener();
  }
}

function update(id: number, patch: Partial<UploadItem>): void {
  setItems(items.map((item) => (item.id === id ? { ...item, ...patch } : item)));
}

function remove(id: number): void {
  jobs.delete(id);
  setItems(items.filter((item) => item.id !== id));
}

/** The API rejects control characters and names longer than 255. */
export function safeName(raw: string): string {
  // biome-ignore lint/suspicious/noControlCharactersInRegex: removing them is the point
  const name = raw.replace(/[\u0000-\u001f\u007f]/g, "").trim() || "file";
  if (name.length <= NAME_MAX) {
    return name;
  }
  const dot = name.lastIndexOf(".");
  const ext = dot > 0 ? name.slice(dot).slice(0, 20) : "";
  return name.slice(0, NAME_MAX - ext.length) + ext;
}

const contentType = (file: File): string =>
  file.type.length <= 100 && /^[\w.+-]+\/[\w.+-]+$/.test(file.type)
    ? file.type
    : "application/octet-stream";

export function addUploads(
  ws: string,
  target: FileTarget,
  files: readonly File[],
  onChange: () => Promise<unknown>,
): void {
  const added = files.map((file): UploadItem => {
    const id = nextId++;
    const name = safeName(file.name);
    const empty = file.size === 0;
    jobs.set(id, {
      id,
      ws,
      target,
      file,
      name,
      sentAll: false,
      abort: new AbortController(),
      onChange,
    });
    return {
      id,
      ws,
      target: targetKey(target),
      name,
      size: file.size,
      sent: 0,
      phase: empty ? "failed" : "queued",
      failure: empty ? "empty" : undefined,
    };
  });
  setItems([...items, ...added]);
  pump();
}

export function retryUpload(id: number): void {
  update(id, { phase: "queued", failure: undefined, sent: 0 });
  pump();
}

/** Stops an upload, or clears a failed one, and frees the space it had reserved. */
export function cancelUpload(id: number): void {
  const job = jobs.get(id);
  if (!job) {
    return;
  }
  job.abort.abort();
  remove(id);
  void discard(job).then(job.onChange);
}

export function resetUploads(): void {
  for (const job of jobs.values()) {
    job.abort.abort();
  }
  jobs.clear();
  running = false;
  setItems([]);
}

/** One file at a time: parallel uploads on a phone only slow each other down. */
function pump(): void {
  if (running) {
    return;
  }
  const next = items.find((item) => item.phase === "queued");
  const job = next ? jobs.get(next.id) : undefined;
  if (!job) {
    return;
  }
  running = true;
  void run(job).finally(() => {
    running = false;
    pump();
  });
}

async function run(job: Job): Promise<void> {
  const { signal } = job.abort;
  let attempt = 0;

  while (!signal.aborted) {
    try {
      await attemptUpload(job);
      if (signal.aborted) {
        return;
      }
      haptic.success();
      // Refetch first, so the file does not vanish for a moment between the two lists.
      await job.onChange();
      remove(job.id);
      return;
    } catch (error) {
      if (signal.aborted) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        clearToken();
      }
      const fatal = fatalFailure(error);
      if (fatal) {
        job.sentAll = false;
        fail(job.id, fatal);
        return;
      }
      if (!navigator.onLine) {
        // Waiting for the network does not use up an attempt.
        update(job.id, { phase: "offline" });
        await pause(undefined, signal);
        continue;
      }
      const delay = RETRY_DELAYS_MS[attempt++];
      if (delay === undefined) {
        fail(job.id, "network");
        return;
      }
      update(job.id, { phase: "retrying" });
      await pause(delay, signal);
    }
  }
}

function fail(id: number, failure: UploadFailure): void {
  haptic.error();
  update(id, { phase: "failed", failure });
}

/** Why trying again is pointless, or null when it is worth it. */
function fatalFailure(error: unknown): UploadFailure | null {
  if (!(error instanceof ApiError)) {
    return null;
  }
  if (error.code === "QUOTA_EXCEEDED") {
    return "quota";
  }
  if (error.code === "NOT_CONFIGURED") {
    return "notConfigured";
  }
  if (error.status === 422) {
    return "tooLarge";
  }
  if (error.status === 409) {
    return "archived";
  }
  const passing = [401, 408, 429].includes(error.status) || error.status >= 500;
  return passing ? null : "other";
}

async function attemptUpload(job: Job): Promise<void> {
  // The answer to the PUT can get lost after the whole file arrived: do not send it twice.
  if (job.sentAll && (await tryConfirm(job))) {
    return;
  }
  job.sentAll = false;

  if (job.slot && Date.now() >= job.slot.expiresAt) {
    await discard(job);
  }
  // Cancelled during one of the waits above: do not reserve space again.
  if (job.abort.signal.aborted) {
    return;
  }
  update(job.id, { phase: "uploading", sent: 0 });
  if (!job.slot) {
    const out = await presignFile(job.ws, {
      original_name: job.name,
      content_type: contentType(job.file),
      size_bytes: job.file.size,
      kind: job.file.type.startsWith("image/") ? "image" : "raw",
      ...("runId" in job.target
        ? { test_run_id: job.target.runId }
        : { sample_id: job.target.sampleId }),
    });
    job.slot = {
      fileId: out.file_id,
      url: out.upload_url,
      headers: out.headers,
      expiresAt: Date.now() + out.expires_in * 1000 - URL_MARGIN_MS,
    };
    if (job.abort.signal.aborted) {
      await discard(job);
      return;
    }
  }

  try {
    await putFile(job.slot.url, job.file, {
      headers: job.slot.headers,
      signal: job.abort.signal,
      onProgress: (sent) => {
        job.sentAll = sent >= job.file.size;
        update(job.id, { sent });
      },
    });
  } catch (error) {
    // The signed address is no longer accepted: ask for a new one next time.
    if (error instanceof PutError && error.status === 403) {
      await discard(job);
    }
    throw error;
  }

  job.sentAll = true;
  if (!(await tryConfirm(job))) {
    job.sentAll = false;
    throw new PutError(0);
  }
}

/** False when the store does not have the file (yet), so it has to be sent again. */
async function tryConfirm(job: Job): Promise<boolean> {
  if (!job.slot) {
    return false;
  }
  update(job.id, { phase: "confirming", sent: job.file.size });
  try {
    await confirmFile(job.ws, job.slot.fileId);
    return true;
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      return false;
    }
    if (error instanceof ApiError && error.status === 404) {
      job.slot = undefined;
      return false;
    }
    throw error;
  }
}

async function discard(job: Job): Promise<void> {
  const slot = job.slot;
  job.slot = undefined;
  job.sentAll = false;
  if (slot) {
    // Best effort: an unconfirmed upload stops counting against the quota after an hour anyway.
    await deleteFile(job.ws, slot.fileId).catch(() => {});
  }
}

/** Waits for `ms` (forever when undefined), or until the network returns or the job is cancelled. */
function pause(ms: number | undefined, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const done = () => {
      clearTimeout(timer);
      window.removeEventListener("online", done);
      signal.removeEventListener("abort", done);
      resolve();
    };
    if (ms !== undefined) {
      timer = setTimeout(done, ms);
    }
    window.addEventListener("online", done);
    signal.addEventListener("abort", done);
  });
}
