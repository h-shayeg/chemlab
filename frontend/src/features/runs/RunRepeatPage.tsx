import { useCallback, useState } from "react";
import { useWatch } from "react-hook-form";
import { useNavigate } from "react-router";
import { ApiError } from "../../api/errors";
import { fa } from "../../i18n/fa";
import { localInputToIso } from "../../lib/format";
import { applyServerErrors } from "../../lib/forms";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useRerun } from "./api";
import { RunFields } from "./RunFields";
import { type RunData, RunLoader } from "./RunLoader";
import { fieldsFor, orNull, type RunFormValues, rerunValues, useRunForm } from "./runForm";
import { type FieldSpec, isSettingChanged, mergeMetadata } from "./schemaFields";

export function RunRepeatPage() {
  useBackButton();
  return <RunLoader>{(data) => <RunRepeatForm {...data} />}</RunLoader>;
}

function RunRepeatForm({ ws, run, sample, testTypes }: RunData) {
  const navigate = useNavigate();
  const [parent] = useState(run);
  const rerun = useRerun(ws, parent.id);
  const [formError, setFormError] = useState<string | null>(null);
  const fields = fieldsFor(testTypes, parent.test_type_code);
  const { form, defaultValues } = useRunForm(testTypes, () => rerunValues(parent, fields));
  const {
    control,
    register,
    handleSubmit,
    setError,
    formState: { errors, isValid },
  } = form;

  const settings = useWatch({ control, name: "metadata" });
  const isSaving = rerun.isPending;

  const onSubmit = useCallback(
    async (values: RunFormValues) => {
      setFormError(null);
      try {
        const created = await rerun.mutateAsync({
          run_at: localInputToIso(values.run_at),
          status: values.status,
          // Sent even when empty: an explicit null stops the server copying the parent's value.
          instrument: orNull(values.instrument),
          operator: orNull(values.operator),
          notes: orNull(values.notes),
          metadata: mergeMetadata(parent.metadata, fields, values.metadata),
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
    [rerun, parent, fields, navigate, setError],
  );

  const onSaveClick = useCallback(() => {
    void handleSubmit(onSubmit)();
  }, [handleSubmit, onSubmit]);

  useMainButton(fa.common.save, onSaveClick, {
    enabled: isValid && !isSaving,
    loading: isSaving,
  });

  function previousValue(field: FieldSpec) {
    if (!settings || !isSettingChanged(field, settings, defaultValues.metadata)) {
      return null;
    }
    const before = defaultValues.metadata[field.key] || fa.runs.rerun.empty;
    return (
      <>
        {fa.runs.rerun.previous(parent.attempt_no, "")}
        <bdi>{before}</bdi>
      </>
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
        <h1 className="text-xl font-bold text-text">{fa.runs.rerun.title}</h1>
        <p className="text-base text-subtitle">
          {fa.runs.form.sampleLabel} <bdi dir="ltr">{sample.code}</bdi>
          {" · "}
          <bdi dir="ltr">{parent.test_type_code}</bdi>
          {" · "}
          {fa.runs.attempt(parent.attempt_no + 1)}
        </p>
        <p className="text-sm text-hint">{fa.runs.rerun.copied(parent.attempt_no)}</p>
      </div>

      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          onSaveClick();
        }}
        className="space-y-4"
      >
        <RunFields
          control={control}
          register={register}
          errors={errors}
          fields={fields}
          typeCode={parent.test_type_code}
          initial={defaultValues.metadata}
          settingHint={previousValue}
        />
      </form>
    </main>
  );
}
