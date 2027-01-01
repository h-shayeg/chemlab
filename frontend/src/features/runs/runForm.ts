import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { type Resolver, useForm } from "react-hook-form";
import { z } from "zod";
import type { RunOut, RunPatch, RunStatus, TestTypeOut } from "../../api/types";
import { fa } from "../../i18n/fa";
import { isoToLocalInput, localInputToIso, nowLocalInput } from "../../lib/format";
import {
  type FieldSpec,
  isSettingChanged,
  mergeMetadata,
  metadataSchema,
  schemaFields,
  settingTexts,
} from "./schemaFields";

export interface RunFormValues {
  test_type_code: string;
  run_at: string;
  status: RunStatus;
  instrument: string;
  operator: string;
  notes: string;
  metadata: Record<string, string>;
}

export function fieldsFor(testTypes: TestTypeOut[], code: string): FieldSpec[] {
  return schemaFields(testTypes.find((t) => t.code === code)?.metadata_schema);
}

export function orNull(text: string): string | null {
  return text.trim() || null;
}

export function emptyRunValues(): RunFormValues {
  return {
    test_type_code: "",
    run_at: nowLocalInput(),
    status: "pending",
    instrument: "",
    operator: "",
    notes: "",
    metadata: {},
  };
}

/** The saved run, as the edit form shows it. */
export function savedRunValues(run: RunOut, fields: FieldSpec[]): RunFormValues {
  return {
    test_type_code: run.test_type_code,
    run_at: isoToLocalInput(run.run_at),
    status: run.status,
    instrument: run.instrument ?? "",
    operator: run.operator ?? "",
    notes: run.notes ?? "",
    metadata: settingTexts(fields, run.metadata),
  };
}

/** A new attempt: what describes the measurement is copied, what describes the outcome is not. */
export function rerunValues(parent: RunOut, fields: FieldSpec[]): RunFormValues {
  return {
    ...savedRunValues(parent, fields),
    run_at: nowLocalInput(),
    status: "pending",
    notes: "",
  };
}

/** Only what the user changed, so that a save does not overwrite the rest. */
export function runPatch(
  saved: RunOut,
  fields: FieldSpec[],
  initial: RunFormValues,
  values: RunFormValues,
): RunPatch {
  const patch: RunPatch = {};
  if (values.run_at !== initial.run_at && values.run_at) {
    patch.run_at = localInputToIso(values.run_at);
  }
  if (values.status !== initial.status) {
    patch.status = values.status;
  }
  for (const key of ["instrument", "operator", "notes"] as const) {
    if (orNull(values[key]) !== orNull(initial[key])) {
      patch[key] = orNull(values[key]);
    }
  }
  if (fields.some((field) => isSettingChanged(field, values.metadata, initial.metadata))) {
    patch.metadata = mergeMetadata(saved.metadata, fields, values.metadata);
  }
  return patch;
}

function makeRunSchema(fields: FieldSpec[]) {
  return z.object({
    test_type_code: z.string().min(1, fa.runs.form.typeRequired),
    run_at: z.string().min(1, fa.runs.form.runAtRequired),
    status: z.enum(["pending", "valid", "failed", "needs_rerun"]),
    instrument: z.string().max(200, fa.runs.form.tooLong(200)),
    operator: z.string().max(200, fa.runs.form.tooLong(200)),
    notes: z.string().max(5000, fa.runs.form.tooLong(5000)),
    metadata: metadataSchema(fields),
  });
}

export function useRunForm(testTypes: TestTypeOut[], initial: () => RunFormValues) {
  const [defaultValues] = useState(initial);

  // The schema depends on the chosen test type, so it is built from the current values.
  const resolver: Resolver<RunFormValues> = (values, context, options) => {
    const merged = { ...defaultValues, ...values };
    const fields = fieldsFor(testTypes, merged.test_type_code);
    // Inputs that just appeared are not registered yet, so fill them with their defaults.
    const complete = {
      ...merged,
      metadata: Object.fromEntries(
        fields.map((field) => [
          field.key,
          values.metadata?.[field.key] ?? defaultValues.metadata[field.key] ?? "",
        ]),
      ),
    };
    return zodResolver(makeRunSchema(fields))(complete, context, options);
  };

  const form = useForm<RunFormValues>({
    resolver,
    mode: "onChange",
    shouldUnregister: true,
    defaultValues,
  });

  return { form, defaultValues };
}
