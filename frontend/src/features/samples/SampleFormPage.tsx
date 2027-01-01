import { zodResolver } from "@hookform/resolvers/zod";
import {
  type InfiniteData,
  type QueryClient,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useCallback, useMemo, useState } from "react";
import { Controller, useFieldArray, useForm } from "react-hook-form";
import { useNavigate, useParams } from "react-router";
import { z } from "zod";
import { ApiError, loadFailed } from "../../api/errors";
import type {
  PageSampleOut,
  SampleOut,
  SamplePatch,
  SampleStatus,
  SynthesisConditions,
} from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { Field } from "../../components/Field";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { Segmented, type SegmentedOption } from "../../components/Segmented";
import { fa } from "../../i18n/fa";
import { todayIso } from "../../lib/format";
import { applyServerErrors } from "../../lib/forms";
import { isFromLastVisit } from "../../lib/lastVisit";
import { parseNumber } from "../../lib/numbers";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useMainButton } from "../../telegram/useMainButton";
import { useSession } from "../auth/hooks";
import { sampleKeys, sampleQuery, useCreateSample, useUpdateSample } from "./api";

const PREFIX_RE = /^[A-Za-z][A-Za-z0-9]{0,9}$/;

const KNOWN_CONDITION_KEYS = new Set([
  "temperature_c",
  "duration_min",
  "ph",
  "solvent",
  "molar_ratio",
  "atmosphere",
  "reagents",
]);

const STATUS_OPTIONS: ReadonlyArray<SegmentedOption<SampleStatus>> = [
  { value: "planned", label: fa.samples.status.planned },
  { value: "done", label: fa.samples.status.done },
  { value: "failed", label: fa.samples.status.failed },
];

const optionalNumber = z.string().refine((val) => {
  const n = parseNumber(val);
  return n === null || (!Number.isNaN(n) && Number.isFinite(n));
}, fa.samples.form.invalidNumber);

const optionalPh = optionalNumber.refine((val) => {
  const n = parseNumber(val);
  return n === null || Number.isNaN(n) || (n >= 0 && n <= 14);
}, fa.samples.form.phRange);

const reagentSchema = z.object({
  name: z.string().trim().min(1, fa.samples.form.reagentNameRequired),
  amount: optionalNumber,
  unit: z.string(),
});

function makeSampleSchema(isEdit: boolean) {
  return z.object({
    code_prefix: isEdit
      ? z.string()
      : z.string().trim().regex(PREFIX_RE, fa.samples.form.prefixInvalid),
    synthesis_date: isEdit ? z.string() : z.string().min(1),
    material_name: z.string().trim().min(1, fa.samples.form.materialRequired).max(200),
    status: z.enum(["planned", "done", "failed"]),
    notes: z.string().max(5000),
    conditions: z.object({
      temperature_c: optionalNumber,
      duration_min: optionalNumber,
      ph: optionalPh,
      solvent: z.string(),
      molar_ratio: z.string(),
      atmosphere: z.string(),
      reagents: z.array(reagentSchema),
    }),
  });
}

const createSampleSchema = makeSampleSchema(false);
const editSampleSchema = makeSampleSchema(true);

type SampleFormValues = z.infer<typeof createSampleSchema>;
type ConditionsFormValues = SampleFormValues["conditions"];
type ReagentFormValues = ConditionsFormValues["reagents"][number];

function toText(value: unknown): string {
  if (value === null || value === undefined) {
    return "";
  }
  return typeof value === "string" || typeof value === "number" ? String(value) : "";
}

function sampleConditionsToForm(raw: unknown): ConditionsFormValues {
  if (typeof raw !== "object" || raw === null) {
    return {
      temperature_c: "",
      duration_min: "",
      ph: "",
      solvent: "",
      molar_ratio: "",
      atmosphere: "",
      reagents: [],
    };
  }
  const map = new Map<string, unknown>(Object.entries(raw));
  const rawReagents = map.get("reagents");
  const reagents: ReagentFormValues[] = [];
  if (Array.isArray(rawReagents)) {
    for (const item of rawReagents) {
      if (typeof item === "object" && item !== null) {
        const row = new Map<string, unknown>(Object.entries(item));
        reagents.push({
          name: toText(row.get("name")),
          amount: toText(row.get("amount")),
          unit: toText(row.get("unit")),
        });
      }
    }
  }
  return {
    temperature_c: toText(map.get("temperature_c")),
    duration_min: toText(map.get("duration_min")),
    ph: toText(map.get("ph")),
    solvent: toText(map.get("solvent")),
    molar_ratio: toText(map.get("molar_ratio")),
    atmosphere: toText(map.get("atmosphere")),
    reagents,
  };
}

function buildConditions(values: ConditionsFormValues): SynthesisConditions {
  const result: SynthesisConditions = {};

  const temperature = parseNumber(values.temperature_c);
  if (temperature !== null && !Number.isNaN(temperature)) {
    result.temperature_c = temperature;
  }

  const duration = parseNumber(values.duration_min);
  if (duration !== null && !Number.isNaN(duration)) {
    result.duration_min = duration;
  }

  const ph = parseNumber(values.ph);
  if (ph !== null && !Number.isNaN(ph)) {
    result.ph = ph;
  }

  const solvent = values.solvent.trim();
  if (solvent !== "") {
    result.solvent = solvent;
  }

  const molarRatio = values.molar_ratio.trim();
  if (molarRatio !== "") {
    result.molar_ratio = molarRatio;
  }

  const atmosphere = values.atmosphere.trim();
  if (atmosphere !== "") {
    result.atmosphere = atmosphere;
  }

  if (values.reagents.length > 0) {
    result.reagents = values.reagents.map((row) => {
      const amount = parseNumber(row.amount);
      const unit = row.unit.trim();
      return {
        name: row.name.trim(),
        amount: amount !== null && !Number.isNaN(amount) ? amount : null,
        unit: unit !== "" ? unit : null,
      };
    });
  }

  return result;
}

function mergeConditions(existing: unknown, next: SynthesisConditions): SynthesisConditions {
  const unknown: Record<string, unknown> = {};
  if (typeof existing === "object" && existing !== null) {
    for (const [key, value] of Object.entries(existing)) {
      if (!KNOWN_CONDITION_KEYS.has(key)) {
        unknown[key] = value;
      }
    }
  }
  return Object.assign(unknown, next);
}

function hasDirtyValue(value: unknown): boolean {
  if (value === true) {
    return true;
  }
  if (Array.isArray(value)) {
    return value.some(hasDirtyValue);
  }
  if (typeof value === "object" && value !== null) {
    return Object.values(value).some(hasDirtyValue);
  }
  return false;
}

function getDefaultPrefix(queryClient: QueryClient, ws: string, projectId: string): string {
  const cached = queryClient.getQueryData<InfiniteData<PageSampleOut>>(
    sampleKeys.list(ws, projectId, null),
  );
  return cached?.pages[0]?.items[0]?.code_prefix ?? "";
}

export function SampleFormPage() {
  useBackButton();
  const { projectId, sampleId } = useParams();
  const { workspace } = useSession();

  if (!workspace) {
    return (
      <main className="px-4 py-6">
        <EmptyState message={fa.samples.notFound} />
      </main>
    );
  }

  if (sampleId) {
    return <EditSampleLoader key={sampleId} ws={workspace.id} sampleId={sampleId} />;
  }

  if (projectId) {
    return <SampleForm key={projectId} ws={workspace.id} projectId={projectId} />;
  }

  return (
    <main className="px-4 py-6">
      <EmptyState message={fa.samples.notFound} />
    </main>
  );
}

function EditSampleLoader({ ws, sampleId }: { ws: string; sampleId: string }) {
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

  return <SampleForm ws={ws} projectId={query.data.project_id} sample={query.data} />;
}

interface SampleFormProps {
  ws: string;
  projectId: string;
  sample?: SampleOut | undefined;
}

function SampleForm({ ws, projectId, sample }: SampleFormProps) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const createSample = useCreateSample(ws);
  const updateSample = useUpdateSample(ws, sample?.id ?? "");

  const defaultValues = useMemo<SampleFormValues>(
    () => ({
      code_prefix: sample ? sample.code_prefix : getDefaultPrefix(queryClient, ws, projectId),
      synthesis_date: sample ? sample.synthesis_date : todayIso(),
      material_name: sample?.material_name ?? "",
      status: sample?.status ?? "done",
      notes: sample?.notes ?? "",
      conditions: sampleConditionsToForm(sample?.conditions),
    }),
    [projectId, queryClient, sample, ws],
  );

  const initialReagentCount = defaultValues.conditions.reagents.length;

  const {
    control,
    register,
    handleSubmit,
    setError,
    formState: { errors, isValid, dirtyFields },
  } = useForm<SampleFormValues>({
    resolver: zodResolver(sample ? editSampleSchema : createSampleSchema),
    mode: "onChange",
    defaultValues,
  });

  const { fields, append, remove } = useFieldArray({
    control,
    name: "conditions.reagents",
  });

  const isSaving = createSample.isPending || updateSample.isPending;

  const onSubmit = useCallback(
    async (values: SampleFormValues) => {
      setFormError(null);
      const nextNotes = values.notes === "" ? null : values.notes;
      try {
        if (sample) {
          const patch: SamplePatch = {};
          if (dirtyFields.material_name) {
            patch.material_name = values.material_name.trim();
          }
          if (dirtyFields.status) {
            patch.status = values.status;
          }
          if (dirtyFields.notes) {
            patch.notes = nextNotes;
          }
          const conditionsDirty =
            hasDirtyValue(dirtyFields.conditions) ||
            values.conditions.reagents.length !== initialReagentCount;
          if (conditionsDirty) {
            patch.conditions = mergeConditions(
              sample.conditions,
              buildConditions(values.conditions),
            );
          }
          if (Object.keys(patch).length > 0) {
            await updateSample.mutateAsync(patch);
          }
          haptic.success();
          void navigate(-1);
        } else {
          const created = await createSample.mutateAsync({
            project_id: projectId,
            code_prefix: values.code_prefix.trim().toUpperCase(),
            material_name: values.material_name.trim(),
            synthesis_date: values.synthesis_date,
            status: values.status,
            notes: nextNotes,
            conditions: buildConditions(values.conditions),
          });
          haptic.success();
          void navigate(`/s/${created.id}`, { replace: true });
        }
      } catch (error) {
        haptic.error();
        if (!applyServerErrors(error, setError)) {
          setFormError(fa.common.saveFailed);
        }
      }
    },
    [
      createSample,
      dirtyFields,
      initialReagentCount,
      navigate,
      projectId,
      sample,
      setError,
      updateSample,
    ],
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

      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void handleSubmit(onSubmit)();
        }}
        className="space-y-4"
      >
        {sample ? null : (
          <>
            <Field
              label={fa.samples.form.prefix}
              dir="ltr"
              autoCapitalize="characters"
              error={errors.code_prefix?.message}
              {...register("code_prefix")}
            />
            <Field
              label={fa.samples.synthesisDate}
              type="date"
              error={errors.synthesis_date?.message}
              {...register("synthesis_date")}
            />
          </>
        )}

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

        <Section title={fa.samples.conditions}>
          <div className="space-y-4 p-4">
            <Field
              label={fa.samples.cond.temperature_c}
              inputMode="decimal"
              dir="ltr"
              error={errors.conditions?.temperature_c?.message}
              {...register("conditions.temperature_c")}
            />
            <Field
              label={fa.samples.cond.duration_min}
              inputMode="decimal"
              dir="ltr"
              error={errors.conditions?.duration_min?.message}
              {...register("conditions.duration_min")}
            />
            <Field
              label={fa.samples.cond.ph}
              inputMode="decimal"
              dir="ltr"
              error={errors.conditions?.ph?.message}
              {...register("conditions.ph")}
            />
            <Field
              label={fa.samples.cond.solvent}
              error={errors.conditions?.solvent?.message}
              {...register("conditions.solvent")}
            />
            <Field
              label={fa.samples.cond.molar_ratio}
              error={errors.conditions?.molar_ratio?.message}
              {...register("conditions.molar_ratio")}
            />
            <Field
              label={fa.samples.cond.atmosphere}
              error={errors.conditions?.atmosphere?.message}
              {...register("conditions.atmosphere")}
            />

            <div className="space-y-3 border-t border-secondary-bg pt-3">
              <div className="text-sm font-medium text-section-header">
                {fa.samples.cond.reagents}
              </div>

              {fields.map((field, index) => (
                <div key={field.id} className="space-y-3 rounded-xl border border-secondary-bg p-3">
                  <div className="flex items-start gap-2">
                    <div className="min-w-0 flex-1">
                      <Field
                        label={fa.samples.form.reagentName}
                        error={errors.conditions?.reagents?.[index]?.name?.message}
                        {...register(`conditions.reagents.${index}.name`)}
                      />
                    </div>
                    <button
                      type="button"
                      aria-label={fa.samples.form.removeReagent}
                      onClick={() => {
                        haptic.tap();
                        remove(index);
                      }}
                      className="mt-7 shrink-0 rounded-lg px-2 py-1 text-base font-medium text-destructive active:opacity-70"
                    >
                      <span aria-hidden="true">×</span>
                    </button>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <Field
                      label={fa.samples.form.reagentAmount}
                      inputMode="decimal"
                      dir="ltr"
                      error={errors.conditions?.reagents?.[index]?.amount?.message}
                      {...register(`conditions.reagents.${index}.amount`)}
                    />
                    <Field
                      label={fa.samples.form.reagentUnit}
                      error={errors.conditions?.reagents?.[index]?.unit?.message}
                      {...register(`conditions.reagents.${index}.unit`)}
                    />
                  </div>
                </div>
              ))}

              <button
                type="button"
                onClick={() => {
                  haptic.tap();
                  append({ name: "", amount: "", unit: "" });
                }}
                className="py-1 text-sm font-medium text-accent active:opacity-70"
              >
                {fa.samples.form.addReagent}
              </button>
            </div>
          </div>
        </Section>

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
