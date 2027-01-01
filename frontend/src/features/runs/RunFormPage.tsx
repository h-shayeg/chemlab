import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { Controller, type FieldError, type Resolver, useForm, useWatch } from "react-hook-form";
import { useNavigate, useParams } from "react-router";
import { z } from "zod";
import { ApiError } from "../../api/errors";
import type { RunStatus, SampleOut, TestTypeOut } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { Field } from "../../components/Field";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { Segmented, type SegmentedOption } from "../../components/Segmented";
import { SelectField } from "../../components/SelectField";
import { fa } from "../../i18n/fa";
import { formatDateTime, localInputToIso, nowLocalInput } from "../../lib/format";
import { applyServerErrors } from "../../lib/forms";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { sampleQuery } from "../samples/api";
import { testTypesQuery } from "../testTypes/api";
import { useCreateRun } from "./api";
import { buildMetadata, type FieldSpec, metadataSchema, schemaFields } from "./schemaFields";

const STATUS_OPTIONS: ReadonlyArray<SegmentedOption<RunStatus>> = [
  { value: "pending", label: fa.runs.status.pending },
  { value: "valid", label: fa.runs.status.valid },
  { value: "failed", label: fa.runs.status.failed },
  { value: "needs_rerun", label: fa.runs.status.needs_rerun },
];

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

interface RunFormValues {
  test_type_code: string;
  run_at: string;
  status: RunStatus;
  instrument: string;
  operator: string;
  notes: string;
  metadata: Record<string, string>;
}

function fieldsFor(testTypes: TestTypeOut[], code: string): FieldSpec[] {
  return schemaFields(testTypes.find((t) => t.code === code)?.metadata_schema);
}

function groupByCategory(testTypes: TestTypeOut[]) {
  const groups = new Map<TestTypeOut["category"], TestTypeOut[]>();
  for (const type of testTypes) {
    groups.set(type.category, [...(groups.get(type.category) ?? []), type]);
  }
  return [...groups];
}

function orNull(text: string): string | null {
  return text.trim() || null;
}

export function RunFormPage() {
  useBackButton();
  const { sampleId } = useParams();
  const { workspace } = useSession();

  if (!workspace || !sampleId) {
    return (
      <main className="px-4 py-6">
        <EmptyState message={fa.samples.notFound} />
      </main>
    );
  }

  return <RunFormLoader key={sampleId} ws={workspace.id} sampleId={sampleId} />;
}

function RunFormLoader({ ws, sampleId }: { ws: string; sampleId: string }) {
  const sampleQ = useQuery(sampleQuery(ws, sampleId));
  const typesQ = useQuery(testTypesQuery());

  if (sampleQ.error instanceof ApiError && sampleQ.error.status === 404) {
    return (
      <main className="px-4 py-6">
        <EmptyState message={fa.samples.notFound} />
      </main>
    );
  }
  if (sampleQ.data && typesQ.data) {
    return <RunForm ws={ws} sample={sampleQ.data} testTypes={typesQ.data} />;
  }
  if (sampleQ.isError || typesQ.isError) {
    return (
      <ErrorScreen
        message={fa.session.error}
        actionText={fa.common.retry}
        onAction={() => {
          void sampleQ.refetch();
          void typesQ.refetch();
        }}
      />
    );
  }
  return <ScreenSkeleton />;
}

interface RunFormProps {
  ws: string;
  sample: SampleOut;
  testTypes: TestTypeOut[];
}

function RunForm({ ws, sample, testTypes }: RunFormProps) {
  const navigate = useNavigate();
  const createRun = useCreateRun(ws);
  const [formError, setFormError] = useState<string | null>(null);
  const [defaultValues] = useState<RunFormValues>(() => ({
    test_type_code: "",
    run_at: nowLocalInput(),
    status: "pending",
    instrument: "",
    operator: "",
    notes: "",
    metadata: {},
  }));

  // The schema depends on the chosen test type, so it is built from the current values.
  const resolver: Resolver<RunFormValues> = (values, context, options) => {
    const fields = fieldsFor(testTypes, values.test_type_code);
    // Inputs that just appeared are not registered yet, so fill them with their defaults.
    const complete = {
      ...defaultValues,
      ...values,
      metadata: Object.fromEntries(
        fields.map((field) => [field.key, values.metadata?.[field.key] ?? ""]),
      ),
    };
    return zodResolver(makeRunSchema(fields))(complete, context, options);
  };

  const {
    control,
    register,
    unregister,
    handleSubmit,
    setError,
    formState: { errors, isValid },
  } = useForm<RunFormValues>({
    resolver,
    mode: "onChange",
    shouldUnregister: true,
    defaultValues,
  });

  const typeCode = useWatch({ control, name: "test_type_code" }) ?? "";
  const runAt = useWatch({ control, name: "run_at" }) ?? defaultValues.run_at;
  const fields = fieldsFor(testTypes, typeCode);
  const isSaving = createRun.isPending;

  const onSubmit = useCallback(
    async (values: RunFormValues) => {
      setFormError(null);
      try {
        const created = await createRun.mutateAsync({
          sample_id: sample.id,
          test_type_code: values.test_type_code,
          run_at: localInputToIso(values.run_at),
          status: values.status,
          instrument: orNull(values.instrument),
          operator: orNull(values.operator),
          notes: orNull(values.notes),
          metadata: buildMetadata(
            fieldsFor(testTypes, values.test_type_code),
            values.metadata ?? {},
          ),
        });
        haptic.success();
        void navigate(`/r/${created.id}`, { replace: true });
      } catch (error) {
        haptic.error();
        if (error instanceof ApiError && error.status === 409) {
          setFormError(fa.runs.form.projectArchived);
        } else if (!applyServerErrors(error, setError)) {
          setFormError(fa.common.saveFailed);
        }
      }
    },
    [createRun, navigate, sample.id, setError, testTypes],
  );

  const onSaveClick = useCallback(() => {
    void handleSubmit(onSubmit)();
  }, [handleSubmit, onSubmit]);

  useMainButton(fa.common.save, onSaveClick, {
    enabled: isValid && !isSaving,
    loading: isSaving,
  });

  function renderSetting(field: FieldSpec) {
    const name = `metadata.${field.key}` as const;
    const error = (errors.metadata?.[field.key] as FieldError | undefined)?.message;
    const numeric = field.kind === "number" || field.kind === "integer";

    return (
      <div key={field.key} className={numeric ? "min-w-0" : "col-span-2 min-w-0"}>
        {field.kind === "enum" ? (
          <SelectField label={field.label} error={error} {...register(name)}>
            <option value="">{fa.runs.form.notSelected}</option>
            {field.options?.map((option) => (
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
      </div>
    );
  }

  return (
    <main className="space-y-5 px-4 py-6 text-start">
      {formError ? (
        <p role="alert" className="rounded-xl bg-destructive/15 px-3 py-2 text-sm text-destructive">
          {formError}
        </p>
      ) : null}

      <div className="space-y-1">
        <h1 className="text-xl font-bold text-text">{fa.runs.new}</h1>
        <p className="text-base text-subtitle">
          {fa.runs.form.sampleLabel} <bdi dir="ltr">{sample.code}</bdi>
        </p>
      </div>

      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          onSaveClick();
        }}
        className="space-y-4"
      >
        <SelectField
          label={fa.runs.form.typeLabel}
          error={errors.test_type_code?.message}
          // Settings of the previous type would fail the new type's validation.
          {...register("test_type_code", { onChange: () => unregister("metadata") })}
        >
          <option value="">{fa.runs.form.chooseType}</option>
          {groupByCategory(testTypes).map(([category, types]) => (
            <optgroup key={category} label={fa.testTypes.category[category]}>
              {types.map((type) => (
                <option key={type.code} value={type.code}>
                  {`${type.name_fa} (${type.code})`}
                </option>
              ))}
            </optgroup>
          ))}
        </SelectField>

        {typeCode ? (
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
            <Field
              label={fa.runs.operator}
              error={errors.operator?.message}
              {...register("operator")}
            />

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
        ) : null}
      </form>
    </main>
  );
}
