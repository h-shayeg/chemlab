import { z } from "zod";
import { fa } from "../../i18n/fa";
import { parseNumber } from "../../lib/numbers";

export type FieldKind = "number" | "integer" | "text" | "enum" | "list";

export interface FieldSpec {
  key: string;
  label: string;
  kind: FieldKind;
  options?: string[] | undefined;
  minimum?: number | undefined;
  maximum?: number | undefined;
  required: boolean;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

function fieldKind(prop: Record<string, unknown>): FieldKind | null {
  switch (prop.type) {
    case "number":
      return "number";
    case "integer":
      return "integer";
    case "string":
      return isStringArray(prop.enum) ? "enum" : "text";
    case "array":
      return isRecord(prop.items) && prop.items.type === "string" ? "list" : null;
    default:
      return null;
  }
}

export function schemaFields(schema: unknown): FieldSpec[] {
  if (!isRecord(schema) || !isRecord(schema.properties)) {
    return [];
  }
  const required = isStringArray(schema.required) ? schema.required : [];
  const fields: FieldSpec[] = [];
  for (const [key, prop] of Object.entries(schema.properties)) {
    if (!isRecord(prop)) {
      continue;
    }
    const kind = fieldKind(prop);
    if (kind === null) {
      continue;
    }
    const title = typeof prop.title === "string" ? prop.title.trim() : "";
    fields.push({
      key,
      label: title || key,
      kind,
      options: isStringArray(prop.enum) ? prop.enum : undefined,
      minimum: typeof prop.minimum === "number" ? prop.minimum : undefined,
      maximum: typeof prop.maximum === "number" ? prop.maximum : undefined,
      required: required.includes(key),
    });
  }
  return fields;
}

function splitList(text: string): string[] {
  return text
    .split(/[,،]/)
    .map((part) => part.trim())
    .filter((part) => part !== "");
}

function fieldError(field: FieldSpec, text: string): string | null {
  const empty = field.kind === "list" ? splitList(text).length === 0 : text.trim() === "";
  if (empty) {
    return field.required ? fa.runs.form.required : null;
  }
  if (field.kind !== "number" && field.kind !== "integer") {
    return null;
  }
  const value = parseNumber(text);
  if (value === null || !Number.isFinite(value)) {
    return fa.samples.form.invalidNumber;
  }
  if (field.kind === "integer" && !Number.isInteger(value)) {
    return fa.runs.form.integerOnly;
  }
  if (field.minimum !== undefined && value < field.minimum) {
    return fa.runs.form.min(field.minimum);
  }
  if (field.maximum !== undefined && value > field.maximum) {
    return fa.runs.form.max(field.maximum);
  }
  return null;
}

export function metadataSchema(fields: FieldSpec[]) {
  return z.object(
    Object.fromEntries(
      fields.map((field) => [
        field.key,
        z.string().superRefine((text, ctx) => {
          const message = fieldError(field, text);
          if (message !== null) {
            ctx.addIssue({ code: "custom", message });
          }
        }),
      ]),
    ),
  );
}

/** A stored setting as the text its input shows. */
export function settingText(value: unknown): string {
  if (value === null || value === undefined) {
    return "";
  }
  if (Array.isArray(value)) {
    return value.map(settingText).join("، ");
  }
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

export function settingTexts(
  fields: FieldSpec[],
  metadata: Record<string, unknown>,
): Record<string, string> {
  return Object.fromEntries(fields.map((field) => [field.key, settingText(metadata[field.key])]));
}

export function isSettingChanged(
  field: FieldSpec,
  values: Record<string, string>,
  initial: Record<string, string>,
): boolean {
  const before = initial[field.key] ?? "";
  return (values[field.key] ?? before).trim() !== before.trim();
}

/**
 * The server replaces metadata as a whole, so start from the saved object. Untouched settings and
 * keys the form cannot show stay exactly as they were.
 */
export function mergeMetadata(
  saved: Record<string, unknown>,
  fields: FieldSpec[],
  values: Record<string, string>,
): Record<string, unknown> {
  const initial = settingTexts(fields, saved);
  const changed = fields.filter((field) => isSettingChanged(field, values, initial));
  const changedKeys = new Set(changed.map((field) => field.key));
  return {
    ...Object.fromEntries(Object.entries(saved).filter(([key]) => !changedKeys.has(key))),
    ...buildMetadata(changed, values),
  };
}

export function buildMetadata(
  fields: FieldSpec[],
  values: Record<string, string>,
): Record<string, number | string | string[]> {
  const result: Record<string, number | string | string[]> = {};
  for (const field of fields) {
    const text = (values[field.key] ?? "").trim();
    if (text === "") {
      continue;
    }
    if (field.kind === "number" || field.kind === "integer") {
      const value = parseNumber(text);
      if (value !== null && Number.isFinite(value)) {
        result[field.key] = value;
      }
    } else if (field.kind === "list") {
      const items = splitList(text);
      if (items.length > 0) {
        result[field.key] = items;
      }
    } else {
      result[field.key] = text;
    }
  }
  return result;
}
