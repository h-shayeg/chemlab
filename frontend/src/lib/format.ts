const persianDateFormatter = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
  dateStyle: "medium",
  timeZone: "UTC",
});

export function formatDate(isoDate: string): string {
  return persianDateFormatter.format(new Date(isoDate));
}

function localDate(date: Date): string {
  const year = String(date.getFullYear()).padStart(4, "0");
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function todayIso(): string {
  return localDate(new Date());
}

const dateTimeFormatter = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return dateTimeFormatter.format(date);
}

function localDateTime(date: Date): string {
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${localDate(date)}T${hours}:${minutes}`;
}

export function nowLocalInput(): string {
  return localDateTime(new Date());
}

/** The value a `datetime-local` input shows for a stored instant: local time, no seconds. */
export function isoToLocalInput(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : localDateTime(date);
}

/** A `datetime-local` value has no zone; `new Date` reads it as local time. */
export function localInputToIso(value: string): string {
  return new Date(value).toISOString();
}

const BYTE_UNITS = ["بایت", "کیلوبایت", "مگابایت", "گیگابایت"] as const;

export function formatBytes(bytes: number): string {
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < BYTE_UNITS.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toLocaleString("fa-IR", { maximumFractionDigits: 1 })} ${BYTE_UNITS[unit]}`;
}
