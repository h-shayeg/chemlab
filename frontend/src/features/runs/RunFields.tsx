import type { ReactNode } from "react";
import {
  type Control,
  Controller,
  type FieldError,
  type FieldErrors,
  type UseFormRegister,
  useWatch,
} from "react-hook-form";
import type { RunStatus } from "../../api/types";
import { Field } from "../../components/Field";
import { Section } from "../../components/Section";
import { Segmented, type SegmentedOption } from "../../components/Segmented";
import { SelectField } from "../../components/SelectField";
import { fa } from "../../i18n/fa";
import { formatDateTime } from "../../lib/format";
import type { RunFormValues } from "./runForm";
import type { FieldSpec } from "./schemaFields";

const STATUS_OPTIONS: ReadonlyArray<SegmentedOption<RunStatus>> = [
  { value: "pending", label: fa.runs.status.pending },
  { value: "valid", label: fa.runs.status.valid },
  { value: "failed", label: fa.runs.status.failed },
  { value: "needs_rerun", label: fa.runs.status.needs_rerun },
];

interface RunFieldsProps {
  control: Control<RunFormValues>;
  register: UseFormRegister<RunFormValues>;
  errors: FieldErrors<RunFormValues>;
  fields: FieldSpec[];
  typeCode: string;
  /** Settings the form started with. */
  initial?: Record<string, string> | undefined;
  settingHint?: ((field: FieldSpec) => ReactNode) | undefined;
}

/** Everything about a run except its type, shared by the create, edit and rerun forms. */
export function RunFields({
  control,
  register,
  errors,
  fields,
  typeCode,
  initial,
  settingHint,
}: RunFieldsProps) {
  const runAt = useWatch({ control, name: "run_at" });

  function renderSetting(field: FieldSpec) {
    const name = `metadata.${field.key}` as const;
    const error = (errors.metadata?.[field.key] as FieldError | undefined)?.message;
    const numeric = field.kind === "number" || field.kind === "integer";
    const saved = initial?.[field.key];
    // A saved choice that the type no longer offers must stay visible, not silently vanish.
    const options =
      saved && !field.options?.includes(saved) ? [...(field.options ?? []), saved] : field.options;
    const hint = settingHint?.(field);

    return (
      <div key={field.key} className={numeric ? "min-w-0" : "col-span-2 min-w-0"}>
        {field.kind === "enum" ? (
          <SelectField label={field.label} error={error} {...register(name)}>
            <option value="">{fa.runs.form.notSelected}</option>
            {options?.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </SelectField>
        ) : (
          <Field
            label={field.label}
            error={error}
            inputMode={numeric ? "decimal" : undefined}
            dir={numeric ? "ltr" : undefined}
            placeholder={field.kind === "list" ? fa.runs.form.listHint : undefined}
            {...register(name)}
          />
        )}
        {hint ? <p className="mt-1.5 text-xs text-hint">{hint}</p> : null}
      </div>
    );
  }

  return (
    <>
      <div className="space-y-1.5">
        <Field
          label={fa.runs.runAt}
          type="datetime-local"
          error={errors.run_at?.message}
          {...register("run_at")}
        />
        {runAt ? <p className="text-xs text-hint">{formatDateTime(runAt)}</p> : null}
      </div>

      <Controller
        control={control}
        name="status"
        render={({ field }) => (
          <Segmented
            label={fa.runs.form.statusLabel}
            options={STATUS_OPTIONS}
            value={field.value}
            onChange={field.onChange}
          />
        )}
      />

      <Field
        label={fa.runs.instrument}
        error={errors.instrument?.message}
        {...register("instrument")}
      />
      <Field label={fa.runs.operator} error={errors.operator?.message} {...register("operator")} />

      <Section title={fa.runs.metadata}>
        {fields.length > 0 ? (
          // Keyed by type so that a setting shared by two types starts empty again.
          <div key={typeCode} className="grid grid-cols-2 items-start gap-x-3 gap-y-4 p-4">
            {fields.map(renderSetting)}
          </div>
        ) : (
          <p className="p-4 text-sm text-hint">{fa.runs.form.noSettings}</p>
        )}
      </Section>

      <Field
        label={fa.samples.notes}
        error={errors.notes?.message}
        multiline
        {...register("notes")}
      />
    </>
  );
}
