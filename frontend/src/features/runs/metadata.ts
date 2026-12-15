import { fa } from "../../i18n/fa";

export interface MetadataRow {
  key: string;
  label: string;
  value: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function formatItem(value: unknown): string {
  if (typeof value === "boolean") {
    return value ? fa.common.yes : fa.common.no;
  }
  if (typeof value === "object" && value !== null) {
    return JSON.stringify(value);
  }
  return String(value);
}

function formatValue(value: unknown): string | null {
  if (value === null || value === undefined || value === "") {
    return null;
  }
  if (Array.isArray(value)) {
    if (value.length === 0) {
      return null;
    }
    return value.map(formatItem).join("، ");
  }
  return formatItem(value);
}

function getLabel(properties: Record<string, unknown> | undefined, key: string): string {
  const prop = properties?.[key];
  if (isRecord(prop) && typeof prop.title === "string" && prop.title.trim().length > 0) {
    return prop.title;
  }
  return key;
}

export function metadataRows(schema: unknown, metadata: unknown): MetadataRow[] {
  if (!isRecord(metadata)) {
    return [];
  }
  const properties =
    isRecord(schema) && isRecord(schema.properties) ? schema.properties : undefined;

  const seen = new Set<string>();
  const keys: string[] = [];

  if (properties) {
    for (const key of Object.keys(properties)) {
      if (Object.hasOwn(metadata, key)) {
        seen.add(key);
        keys.push(key);
      }
    }
  }
  for (const key of Object.keys(metadata)) {
    if (!seen.has(key)) {
      keys.push(key);
    }
  }

  const rows: MetadataRow[] = [];
  for (const key of keys) {
    const formatted = formatValue(metadata[key]);
    if (formatted === null) {
      continue;
    }
    rows.push({
      key,
      label: getLabel(properties, key),
      value: formatted,
    });
  }
  return rows;
}
