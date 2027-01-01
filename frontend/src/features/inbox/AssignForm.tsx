import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";
import { loadFailed } from "../../api/errors";
import type { SampleOut } from "../../api/types";
import { LoadMore } from "../../components/LoadMore";
import { SelectField } from "../../components/SelectField";
import { fa } from "../../i18n/fa";
import { formatDateTime } from "../../lib/format";
import { haptic } from "../../telegram/haptics";
import { useMainButton } from "../../telegram/useMainButton";
import { useAssignFile } from "../files/api";
import { projectListQuery } from "../projects/api";
import { sampleRunsQuery } from "../runs/api";
import { sampleListQuery } from "../samples/api";
import { useTestTypeMap } from "../testTypes/api";

interface AssignFormProps {
  ws: string;
  fileId: string;
  onAttached: (sample: SampleOut) => void;
}

/** Project, then sample, then the sample itself or one of its test runs. */
export function AssignForm({ ws, fileId, onAttached }: AssignFormProps) {
  const [projectId, setProjectId] = useState("");
  const [sample, setSample] = useState<SampleOut | null>(null);
  const [runId, setRunId] = useState("");
  const assign = useAssignFile(ws);

  const projects = useInfiniteQuery(projectListQuery(ws, "active"));
  const samples = useInfiniteQuery({
    ...sampleListQuery(ws, projectId, null),
    enabled: projectId !== "",
  });
  const runs = useInfiniteQuery({
    ...sampleRunsQuery(ws, sample?.id ?? ""),
    enabled: sample !== null,
  });
  const { data: testTypes } = useTestTypeMap();

  const projectItems = projects.data?.pages.flatMap((page) => page.items) ?? [];
  const sampleItems = samples.data?.pages.flatMap((page) => page.items) ?? [];
  const runItems = runs.data?.pages.flatMap((page) => page.items) ?? [];
  const failed = [projects, samples, runs].find(loadFailed);

  async function submit() {
    if (!sample || assign.isPending) {
      return;
    }
    try {
      await assign.mutateAsync({
        fileId,
        target: runId === "" ? { sampleId: sample.id } : { runId },
      });
      haptic.success();
      onAttached(sample);
    } catch {
      haptic.error();
    }
  }

  useMainButton(
    fa.inbox.submit,
    () => {
      void submit();
    },
    { enabled: sample !== null && !assign.isPending, loading: assign.isPending },
  );

  return (
    <div className="space-y-3 pt-2">
      <SelectField
        label={fa.inbox.project}
        name="project"
        onBlur={async () => {}}
        onChange={async (event) => {
          setProjectId((event.target as HTMLSelectElement).value);
          setSample(null);
          setRunId("");
        }}
      >
        <option value="">{fa.inbox.chooseProject}</option>
        {projectItems.map((project) => (
          <option key={project.id} value={project.id}>
            {project.title}
          </option>
        ))}
      </SelectField>
      <LoadMore
        hasNextPage={projects.hasNextPage}
        isLoading={projects.isFetchingNextPage}
        onLoadMore={() => {
          void projects.fetchNextPage();
        }}
      />
      {projects.isSuccess && projectItems.length === 0 ? (
        <p className="text-sm text-hint">{fa.inbox.noProjects}</p>
      ) : null}

      {projectId !== "" ? (
        <>
          <SelectField
            // A new project starts with no sample chosen.
            key={projectId}
            label={fa.inbox.sample}
            name="sample"
            onBlur={async () => {}}
            onChange={async (event) => {
              const id = (event.target as HTMLSelectElement).value;
              setSample(sampleItems.find((item) => item.id === id) ?? null);
              setRunId("");
            }}
          >
            <option value="">{fa.inbox.chooseSample}</option>
            {sampleItems.map((item) => (
              <option key={item.id} value={item.id}>
                {`${item.code} · ${item.material_name}`}
              </option>
            ))}
          </SelectField>
          <LoadMore
            hasNextPage={samples.hasNextPage}
            isLoading={samples.isFetchingNextPage}
            onLoadMore={() => {
              void samples.fetchNextPage();
            }}
          />
          {samples.isSuccess && sampleItems.length === 0 ? (
            <p className="text-sm text-hint">{fa.inbox.noSamples}</p>
          ) : null}
        </>
      ) : null}

      {sample && runItems.length > 0 ? (
        <>
          <SelectField
            key={sample.id}
            label={fa.inbox.target}
            name="run"
            onBlur={async () => {}}
            onChange={async (event) => {
              setRunId((event.target as HTMLSelectElement).value);
            }}
          >
            <option value="">{fa.inbox.sampleItself}</option>
            {runItems.map((run) => {
              const type = testTypes?.get(run.test_type_code)?.name_fa ?? run.test_type_code;
              const parts = [type, formatDateTime(run.run_at)];
              if (run.attempt_no > 1) {
                parts.push(fa.runs.attempt(run.attempt_no));
              }
              return (
                <option key={run.id} value={run.id}>
                  {parts.join(" · ")}
                </option>
              );
            })}
          </SelectField>
          <LoadMore
            hasNextPage={runs.hasNextPage}
            isLoading={runs.isFetchingNextPage}
            onLoadMore={() => {
              void runs.fetchNextPage();
            }}
          />
        </>
      ) : null}

      {failed ? (
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm text-destructive">{fa.common.actionFailed}</p>
          <button
            type="button"
            onClick={() => {
              void failed.refetch();
            }}
            className="rounded-lg py-1 text-sm font-medium text-accent active:opacity-70"
          >
            {fa.common.retry}
          </button>
        </div>
      ) : null}
      {assign.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {fa.inbox.failed}
        </p>
      ) : null}
    </div>
  );
}
