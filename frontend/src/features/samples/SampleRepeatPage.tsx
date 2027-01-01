import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useMemo, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { useNavigate, useParams } from "react-router";
import { z } from "zod";
import { ApiError, loadFailed } from "../../api/errors";
import type { SampleOut, SampleRepeatIn, SampleStatus } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { Field } from "../../components/Field";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Segmented, type SegmentedOption } from "../../components/Segmented";
import { fa } from "../../i18n/fa";
import { todayIso } from "../../lib/format";
import { applyServerErrors } from "../../lib/forms";
import { isFromLastVisit } from "../../lib/lastVisit";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { sampleQuery, useRepeatSample } from "./api";

const STATUS_OPTIONS: ReadonlyArray<SegmentedOption<SampleStatus>> = [
  { value: "planned", label: fa.samples.status.planned },
  { value: "done", label: fa.samples.status.done },
  { value: "failed", label: fa.samples.status.failed },
];

const repeatSampleSchema = z.object({
  synthesis_date: z.string().min(1),
  material_name: z.string().trim().min(1, fa.samples.form.materialRequired).max(200),
  status: z.enum(["planned", "done", "failed"]),
  notes: z.string().max(5000),
});

type RepeatSampleFormValues = z.infer<typeof repeatSampleSchema>;

export function SampleRepeatPage() {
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

  return <RepeatSampleLoader key={sampleId} ws={workspace.id} sampleId={sampleId} />;
}

function RepeatSampleLoader({ ws, sampleId }: { ws: string; sampleId: string }) {
  const query = useQuery(sampleQuery(ws, sampleId));

  const outdated = isFromLastVisit(query);
  if (query.isPending || (outdated && query.isFetching)) {
    return <ScreenSkeleton />;
  }

  if (!query.data || outdated || loadFailed(query)) {
    if (query.error instanceof ApiError && query.error.status === 404) {
      return (
        <main className="px-4 py-6">
          <EmptyState message={fa.samples.notFound} />
        </main>
      );
    }
    return (
      <ErrorScreen
        message={fa.session.error}
        actionText={fa.common.retry}
        onAction={() => {
          void query.refetch();
        }}
      />
    );
  }

  return <SampleRepeatForm ws={ws} parent={query.data} />;
}

function SampleRepeatForm({ ws, parent }: { ws: string; parent: SampleOut }) {
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);
  const repeatSample = useRepeatSample(ws, parent.id);

  const defaultValues = useMemo<RepeatSampleFormValues>(
    () => ({
      synthesis_date: todayIso(),
      material_name: parent.material_name,
      status: "done",
      notes: "",
    }),
    [parent.material_name],
  );

  const {
    control,
    register,
    handleSubmit,
    setError,
    formState: { errors, isValid },
  } = useForm<RepeatSampleFormValues>({
    resolver: zodResolver(repeatSampleSchema),
    mode: "onChange",
    defaultValues,
  });

  const isSaving = repeatSample.isPending;

  const onSubmit = useCallback(
    async (values: RepeatSampleFormValues) => {
      setFormError(null);
      const body: SampleRepeatIn = {
        synthesis_date: values.synthesis_date,
        status: values.status,
        notes: values.notes === "" ? null : values.notes,
      };
      const trimmedMaterial = values.material_name.trim();
      if (trimmedMaterial !== parent.material_name) {
        body.material_name = trimmedMaterial;
      }
      try {
        const created = await repeatSample.mutateAsync(body);
        haptic.success();
        void navigate(`/s/${created.id}`, { replace: true });
      } catch (error) {
        haptic.error();
        if (error instanceof ApiError && error.status === 409) {
          setFormError(fa.samples.repeat.projectArchived);
        } else if (!applyServerErrors(error, setError)) {
          setFormError(fa.common.saveFailed);
        }
      }
    },
    [navigate, parent.material_name, repeatSample, setError],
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
      <div className="space-y-1">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h1 className="text-xl font-bold text-text">{fa.samples.repeat.title}</h1>
          <span className="break-all text-sm font-medium text-subtitle">
            <bdi dir="ltr">{parent.code}</bdi>
          </span>
        </div>
        <p className="text-sm text-subtitle">{fa.samples.repeat.info}</p>
      </div>

      {formError ? (
        <p role="alert" className="rounded-xl bg-destructive/15 px-3 py-2 text-sm text-destructive">
          {formError}
        </p>
      ) : null}

      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void handleSubmit(onSubmit)();
        }}
        className="space-y-4"
      >
        <Field
          label={fa.samples.synthesisDate}
          type="date"
          error={errors.synthesis_date?.message}
          {...register("synthesis_date")}
        />

        <Field
          label={fa.samples.material}
          error={errors.material_name?.message}
          {...register("material_name")}
        />

        <Controller
          control={control}
          name="status"
          render={({ field }) => (
            <Segmented
              label={fa.samples.statusLabel}
              options={STATUS_OPTIONS}
              value={field.value}
              onChange={field.onChange}
            />
          )}
        />

        <Field
          label={fa.samples.notes}
          error={errors.notes?.message}
          multiline
          {...register("notes")}
        />
      </form>
    </main>
  );
}
