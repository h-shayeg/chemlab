import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { loadFailed } from "../../api/errors";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { useMainButton } from "../../telegram/useMainButton";
import { projectQuery } from "../projects/api";
import { sampleRunsQuery } from "./api";

function NewRunMainButton({ sampleId }: { sampleId: string }) {
  const navigate = useNavigate();
  useMainButton(fa.runs.new, () => {
    haptic.tap();
    void navigate(`/s/${sampleId}/new-run`);
  });
  return null;
}

export function NewRunButton({
  ws,
  projectId,
  sampleId,
}: {
  ws: string;
  projectId: string;
  sampleId: string;
}) {
  const { data: project } = useQuery(projectQuery(ws, projectId));
  // A failed run list uses the MainButton for "retry"; two handlers would both fire.
  const runsFailed = loadFailed(useInfiniteQuery(sampleRunsQuery(ws, sampleId)));
  return project?.status === "active" && !runsFailed ? (
    <NewRunMainButton sampleId={sampleId} />
  ) : null;
}
