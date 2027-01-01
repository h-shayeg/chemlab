import type { FieldPath, FieldValues, UseFormSetError } from "react-hook-form";
import { ApiError } from "../api/errors";

interface ValidationDetail {
  loc: (string | number)[];
  msg: string;
}

function isValidationDetail(item: unknown): item is ValidationDetail {
  if (typeof item !== "object" || item === null) {
    return false;
  }
  const { loc, msg } = item as { loc?: unknown; msg?: unknown };
  return (
    Array.isArray(loc) &&
    loc.every((part) => typeof part === "string" || typeof part === "number") &&
    typeof msg === "string"
  );
}

export function applyServerErrors<TFieldValues extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<TFieldValues>,
): boolean {
  if (!(error instanceof ApiError) || error.status !== 422 || !Array.isArray(error.details)) {
    return false;
  }

  let applied = false;
  for (const item of error.details) {
    if (!isValidationDetail(item)) {
      continue;
    }
    const [head, ...rest] = item.loc;
    const path = head === "body" || head === "query" || head === "path" ? rest : item.loc;
    if (path.length === 0) {
      continue;
    }
    setError(path.join(".") as FieldPath<TFieldValues>, { message: item.msg });
    applied = true;
  }
  return applied;
}
