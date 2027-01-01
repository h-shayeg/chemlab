import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { useNavigate, useSearchParams } from "react-router";
import { loadFailed } from "../../api/errors";
import type { TestTypeOut } from "../../api/types";
import { EmptyState } from "../../components/EmptyState";
import { ErrorScreen } from "../../components/ErrorScreen";
import { Field } from "../../components/Field";
import { ListItem } from "../../components/ListItem";
import { LoadMore } from "../../components/LoadMore";
import { ScreenSkeleton } from "../../components/ScreenSkeleton";
import { Section } from "../../components/Section";
import { SelectField } from "../../components/SelectField";
import { fa } from "../../i18n/fa";
import { formatDate } from "../../lib/format";
import { haptic } from "../../telegram/haptics";
import { useBackButton } from "../../telegram/useBackButton";
import { useSession } from "../auth/hooks";
import { fieldsFor } from "../runs/runForm";
import type { FieldSpec } from "../runs/schemaFields";
import { sampleQuery } from "../samples/api";
import { SampleStatusBadge } from "../samples/SampleStatusBadge";
import { testTypesQuery } from "../testTypes/api";
import { searchQuery } from "./api";
import {
  isInvalidNumber,
  NUMBER_CONDITIONS,
  readValues,
  type SearchParams,
  type SearchValues,
  searchParams,
  TEXT_CONDITIONS,
  writeValues,
} from "./filters";

const TYPING_PAUSE_MS = 400;

export function SearchPage() {
  useBackButton();
  const { workspace } = useSession();
  const types = useQuery(testTypesQuery());

  if (types.isPending && types.fetchStatus !== "paused") {
    return <ScreenSkeleton />;
  }
  if (!workspace || !types.data) {
    return (
      <ErrorScreen
        message={fa.session.error}
        actionText={fa.common.retry}
        onAction={() => {
          void types.refetch();
        }}
      />
    );
  }
  return <Search key={workspace.id} ws={workspace.id} testTypes={types.data} />;
}

function Search({ ws, testTypes }: { ws: string; testTypes: TestTypeOut[] }) {
  const [url, setUrl] = useSearchParams();
  const [initial] = useState(() => readValues(url));
  const { control, register, unregister } = useForm<SearchValues>({ defaultValues: initial });
  const watched = useWatch({ control }) as SearchValues;
  const fields = fieldsFor(testTypes, watched.type);
  // As text, so that an unchanged form does not restart the pause below.
  const typed = writeValues(watched).toString();
  const [settled, setSettled] = useState(() => writeValues(initial).toString());

  useEffect(() => {
    const timer = window.setTimeout(() => setSettled(typed), TYPING_PAUSE_MS);
    return () => window.clearTimeout(timer);
  }, [typed]);

  const current = url.toString();
  useEffect(() => {
    if (settled !== current) {
      setUrl(settled, { replace: true });
    }
  }, [settled, current, setUrl]);

  const applied = readValues(new URLSearchParams(settled));
  const params = searchParams(applied, fieldsFor(testTypes, applied.type));
  const hasMore =
    initial.from !== "" ||
    initial.to !== "" ||
    Object.values(initial.conditions).some(Boolean) ||
    Object.values(initial.meta ?? {}).some(Boolean);
  const typeField = register("type");

  const numberError = (text: string | undefined) =>
    isInvalidNumber(text ?? "") ? fa.samples.form.invalidNumber : undefined;

  function settingInput(field: FieldSpec) {
    const name = `meta.${field.key}` as const;
    if (field.kind === "enum") {
      return (
        <SelectField key={name} label={field.label} {...register(name)}>
          <option value="">{fa.search.anyType}</option>
          {field.options?.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </SelectField>
      );
    }
    const numeric = field.kind === "number" || field.kind === "integer";
    return (
      <Field
        key={name}
        label={field.label}
        inputMode={numeric ? "decimal" : undefined}
        dir="auto"
        error={numeric ? numberError(watched.meta?.[field.key]) : undefined}
        {...register(name)}
      />
    );
  }

  return (
    <main className="space-y-4 px-4 py-6 text-start">
      <h1 className="text-xl font-bold text-text">{fa.search.title}</h1>

      <form noValidate className="space-y-4" onSubmit={(event) => event.preventDefault()}>
        <Field label={fa.search.text} dir="auto" maxLength={200} {...register("q")} />
        <SelectField
          label={fa.search.testType}
          {...typeField}
          onChange={async (event) => {
            // Settings belong to one test type.
            unregister("meta");
            await typeField.onChange(event);
          }}
        >
          <option value="">{fa.search.anyType}</option>
          {testTypes.map((type) => (
            <option key={type.code} value={type.code}>
              {`${type.name_fa} (${type.code})`}
            </option>
          ))}
        </SelectField>

        <details open={hasMore || undefined}>
          <summary className="cursor-pointer text-sm font-medium text-accent">
            {fa.search.more}
          </summary>
          <div className="mt-3 space-y-4">
            <p className="text-xs text-hint">{fa.search.exactHint}</p>
            <div className="grid grid-cols-2 gap-3">
              <Field label={fa.search.dateFrom} type="date" {...register("from")} />
              <Field label={fa.search.dateTo} type="date" {...register("to")} />
            </div>

            <h2 className="text-sm font-bold text-text">{fa.samples.conditions}</h2>
            {TEXT_CONDITIONS.map((key) => (
              <Field
                key={key}
                label={fa.samples.cond[key]}
                dir="auto"
                {...register(`conditions.${key}`)}
              />
            ))}
            {NUMBER_CONDITIONS.map((key) => (
              <Field
                key={key}
                label={fa.samples.cond[key]}
                inputMode="decimal"
                dir="ltr"
                error={numberError(watched.conditions?.[key])}
                {...register(`conditions.${key}`)}
              />
            ))}
            <Field label={fa.search.reagent} dir="auto" {...register("conditions.reagent")} />

            {fields.length > 0 ? (
              <>
                <h2 className="text-sm font-bold text-text">{fa.search.settings}</h2>
                {fields.map(settingInput)}
              </>
            ) : null}
          </div>
        </details>
      </form>

      <Results ws={ws} params={params} />
    </main>
  );
}

function Results({ ws, params }: { ws: string; params: SearchParams }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const query = useInfiniteQuery(searchQuery(ws, params));
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  const title = Object.keys(params).length === 0 ? fa.search.latest : fa.search.results;

  if (query.isPending) {
    return query.fetchStatus === "paused" ? (
      <EmptyState message={fa.search.offline} />
    ) : (
      <ScreenSkeleton />
    );
  }
  if (loadFailed(query)) {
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
  if (items.length === 0) {
    return <EmptyState message={fa.search.empty} />;
  }

  return (
    <div>
      <Section title={title}>
        {items.map((sample) => (
          <ListItem
            key={sample.id}
            title={<bdi dir="ltr">{sample.code}</bdi>}
            subtitle={[
              sample.material_name,
              formatDate(sample.synthesis_date),
              sample.project_title,
            ].join(" · ")}
            trailing={<SampleStatusBadge status={sample.status} />}
            onClick={() => {
              haptic.tap();
              void navigate(`/s/${sample.id}`);
            }}
            onPrefetch={() => {
              void queryClient.prefetchQuery(sampleQuery(ws, sample.id));
            }}
          />
        ))}
      </Section>
      <LoadMore
        hasNextPage={query.hasNextPage}
        isLoading={query.isFetchingNextPage}
        onLoadMore={() => {
          void query.fetchNextPage();
        }}
      />
    </div>
  );
}
