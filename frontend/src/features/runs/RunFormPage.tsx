import { useQuery } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { useWatch } from "react-hook-form";
import { useNavigate, useParams } from "react-router";
import { ApiError } from "../../api/errors";
import type { SampleOut, TestTypeOut } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { SelectField } from "../../components/SelectField";
import { fa } from "../../i18n/fa";
import { localInputToIso } from "../../lib/format";
import { applyServerErrors } from "../../lib/forms";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { sampleQuery } from "../samples/api";
import { testTypesQuery } from "../testTypes/api";
import { useCreateRun } from "./api";
import { RunFields } from "./RunFields";
import { emptyRunValues, fieldsFor, orNull, type RunFormValues, useRunForm } from "./runForm";
import { buildMetadata } from "./schemaFields";

function groupByCategory(testTypes: TestTypeOut[]) {
  const groups = new Map<TestTypeOut["category"], TestTypeOut[]>();
  for (const type of testTypes) {
    groups.set(type.category, [...(groups.get(type.category) ?? []), type]);
  }
  return [...groups];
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
  const {
    control,
    register,
    unregister,
    handleSubmit,
    setError,
    formState: { errors, isValid },
  } = useRunForm(testTypes, emptyRunValues).form;

  const typeCode = useWatch({ control, name: "test_type_code" }) ?? "";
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
          <RunFields
            control={control}
            register={register}
            errors={errors}
            fields={fields}
            typeCode={typeCode}
          />
        ) : null}
      </form>
    </main>
  );
}
