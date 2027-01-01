import type { RunOut } from "../../api/types";
import { Section } from "../../components/Section";
import { fa } from "../../i18n/fa";
import { formatDateTime } from "../../lib/format";
import { RunStatusBadge } from "./RunStatusBadge";

interface RunLineageProps {
  runs: RunOut[];
  currentId: string;
  onOpen: (id: string) => void;
}

/** Every attempt of one test, oldest first, on a vertical line. */
export function RunLineage({ runs, currentId, onOpen }: RunLineageProps) {
  const byId = new Map(runs.map((run) => [run.id, run]));
  // Two reruns of the same run share an attempt number; those rows say which run they repeat.
  const counts = new Map<number, number>();
  for (const run of runs) {
    counts.set(run.attempt_no, (counts.get(run.attempt_no) ?? 0) + 1);
  }

  return (
    <Section title={fa.runs.lineage.title}>
      <ol>
        {runs.map((run, index) => {
          const current = run.id === currentId;
          const parent = run.parent_run_id ? byId.get(run.parent_run_id) : undefined;
          const shared = (counts.get(run.attempt_no) ?? 0) > 1;
          const row = (
            <>
              <span
                aria-hidden="true"
                className="flex w-7 shrink-0 flex-col items-center self-stretch"
              >
                <span className={`w-0.5 flex-1 ${index > 0 ? "bg-secondary-bg" : ""}`} />
                <span
                  className={`flex size-7 items-center justify-center rounded-full text-sm font-semibold ${
                    current ? "bg-button text-button-text" : "bg-secondary-bg text-text"
                  }`}
                >
                  {run.attempt_no.toLocaleString("fa-IR")}
                </span>
                <span
                  className={`w-0.5 flex-1 ${index < runs.length - 1 ? "bg-secondary-bg" : ""}`}
                />
              </span>
              <span className="min-w-0 flex-1 py-3">
                <span className="block text-base font-medium text-text">
                  {fa.runs.attempt(run.attempt_no)}
                  {current ? (
                    <span className="text-xs text-hint"> {fa.runs.lineage.current}</span>
                  ) : null}
                </span>
                <span className="mt-0.5 block text-sm text-hint">{formatDateTime(run.run_at)}</span>
                {shared && parent ? (
                  <span className="mt-0.5 block text-sm text-hint">
                    {fa.runs.repeatOf(parent.attempt_no)}
                  </span>
                ) : null}
              </span>
              <span className="shrink-0">
                <RunStatusBadge status={run.status} />
              </span>
            </>
          );
          const className = "flex w-full items-center gap-3 px-4 text-start";

          return (
            <li key={run.id}>
              {current ? (
                <div aria-current="true" className={className}>
                  {row}
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    onOpen(run.id);
                  }}
                  className={`${className} active:opacity-70`}
                >
                  {row}
                </button>
              )}
            </li>
          );
        })}
      </ol>
    </Section>
  );
}
