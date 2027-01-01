import { useCallback, useState } from "react";
import { useWatch } from "react-hook-form";
import { useLocation, useNavigate } from "react-router";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { applyServerErrors } from "../../lib/forms";
import { goBackOr } from "../../lib/nav";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useUpdateRun } from "./api";
import { RunFields } from "./RunFields";
import { type RunData, RunLoader } from "./RunLoader";
import { fieldsFor, type RunFormValues, runPatch, savedRunValues, useRunForm } from "./runForm";

export function RunEditPage() {
  useBackButton();
  return <RunLoader>{(data) => <RunEditForm {...data} />}</RunLoader>;
}

function RunEditForm({ ws, run, sample, testTypes }: RunData) {
  const navigate = useNavigate();
  const location = useLocation();
  // Changes are measured against the run as it was when the form opened.
  const [saved] = useState(run);
  const updateRun = useUpdateRun(ws, saved.id);
  const [formError, setFormError] = useState<string | null>(null);
  const testType = testTypes.find((type) => type.code === saved.test_type_code);
  const fields = fieldsFor(testTypes, saved.test_type_code);
  const { form, defaultValues } = useRunForm(testTypes, () => savedRunValues(saved, fields));
  const {
    control,
    register,
    handleSubmit,
    setError,
    formState: { errors, isValid },
  } = form;

  const values = useWatch({ control });
  const changes = runPatch(saved, fields, defaultValues, {
    ...defaultValues,
    ...values,
    metadata: { ...defaultValues.metadata, ...(values.metadata as Record<string, string>) },
  });
  const isChanged = Object.keys(changes).length > 0;
  const isSaving = updateRun.isPending;

  const onSubmit = useCallback(
    async (submitted: RunFormValues) => {
      setFormError(null);
      try {
        await updateRun.mutateAsync(runPatch(saved, fields, defaultValues, submitted));
        haptic.success();
        goBackOr(navigate, location, `/r/${saved.id}`);
      } catch (error) {
        haptic.error();
        if (!applyServerErrors(error, setError)) {
          setFormError(fa.common.saveFailed);
        }
      }
    },
    [updateRun, saved, fields, defaultValues, navigate, location, setError],
  );

  const onSaveClick = useCallback(() => {
    void handleSubmit(onSubmit)();
  }, [handleSubmit, onSubmit]);

  useMainButton(fa.common.save, onSaveClick, {
    enabled: isChanged && isValid && !isSaving,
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
        <h1 className="text-xl font-bold text-text">{fa.runs.edit.title}</h1>
        <p className="text-base text-subtitle">
          {fa.runs.form.sampleLabel} <bdi dir="ltr">{sample.code}</bdi>
        </p>
      </div>

      <div className="space-y-1.5">
        <Section title={fa.runs.form.typeLabel}>
          <p className="px-4 py-3 text-base font-medium text-text">
            {testType ? `${testType.name_fa} (${testType.code})` : saved.test_type_code}
          </p>
        </Section>
        <p className="px-1 text-xs text-hint">{fa.runs.edit.typeFixed}</p>
      </div>

      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          if (isChanged) {
            onSaveClick();
          }
        }}
        className="space-y-4"
      >
        <RunFields
          control={control}
          register={register}
          errors={errors}
          fields={fields}
          typeCode={saved.test_type_code}
          initial={defaultValues.metadata}
        />
      </form>
    </main>
  );
}
