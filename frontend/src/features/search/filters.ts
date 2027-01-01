import { parseNumber } from "../../lib/numbers";
import { buildMetadata, type FieldSpec } from "../runs/schemaFields";

export const TEXT_CONDITIONS = ["solvent", "atmosphere", "molar_ratio"] as const;
export const NUMBER_CONDITIONS = ["temperature_c", "duration_min", "ph"] as const;
const CONDITIONS = [...TEXT_CONDITIONS, ...NUMBER_CONDITIONS, "reagent"] as const;

type ConditionKey = (typeof CONDITIONS)[number];

export interface SearchValues {
  q: string;
  type: string;
  from: string;
  to: string;
  conditions: Record<ConditionKey, string>;
  /** Settings of the chosen test type, by schema key. Missing right after the type changes. */
  meta?: Record<string, string>;
}

/** What the API takes. */
export interface SearchParams {
  q?: string;
  test_type?: string;
  date_from?: string;
  date_to?: string;
  conditions?: string;
  run_metadata?: string;
}

/** The filters live in the address, so coming back from a sample keeps them. */
export function readValues(url: URLSearchParams): SearchValues {
  const meta: Record<string, string> = {};
  for (const [key, value] of url) {
    if (key.startsWith("m.")) {
      meta[key.slice(2)] = value;
    }
  }
  const conditions = Object.fromEntries(
    CONDITIONS.map((key) => [key, url.get(`c.${key}`) ?? ""]),
  ) as Record<ConditionKey, string>;
  return {
    q: url.get("q") ?? "",
    type: url.get("type") ?? "",
    from: url.get("from") ?? "",
    to: url.get("to") ?? "",
    conditions,
    meta,
  };
}

export function writeValues(values: SearchValues): URLSearchParams {
  const url = new URLSearchParams();
  const put = (key: string, value: string | undefined) => {
    if (value) {
      url.set(key, value);
    }
  };
  put("q", values.q);
  put("type", values.type);
  put("from", values.from);
  put("to", values.to);
  for (const key of CONDITIONS) {
    put(`c.${key}`, values.conditions[key]);
  }
  for (const [key, value] of Object.entries(values.meta ?? {})) {
    put(`m.${key}`, value);
  }
  return url;
}

export function searchParams(values: SearchValues, fields: FieldSpec[]): SearchParams {
  const params: SearchParams = {};
  const q = values.q.trim();
  if (q) {
    params.q = q;
  }
  if (values.type) {
    params.test_type = values.type;
  }
  if (values.from) {
    params.date_from = values.from;
  }
  if (values.to) {
    params.date_to = values.to;
  }

  const conditions: Record<string, unknown> = {};
  for (const key of TEXT_CONDITIONS) {
    const text = values.conditions[key].trim();
    if (text) {
      conditions[key] = text;
    }
  }
  for (const key of NUMBER_CONDITIONS) {
    const number = parseNumber(values.conditions[key]);
    if (number !== null && Number.isFinite(number)) {
      conditions[key] = number;
    }
  }
  const reagent = values.conditions.reagent.trim();
  if (reagent) {
    conditions.reagents = [{ name: reagent }];
  }
  if (Object.keys(conditions).length > 0) {
    params.conditions = JSON.stringify(conditions);
  }

  const settings = buildMetadata(fields, values.meta ?? {});
  if (Object.keys(settings).length > 0) {
    params.run_metadata = JSON.stringify(settings);
  }
  return params;
}

export function isInvalidNumber(text: string): boolean {
  const number = parseNumber(text);
  return number !== null && !Number.isFinite(number);
}
