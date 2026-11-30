import { useMemo } from "react";
import { unitProgress, type UnitProgress } from "../domain/progress";
import { useCompletedSet } from "./useCompletedSet";

/** Per-unit status/progress for Home. Pair with `resumeTarget(data)` for the Resume button. */
export function useUnitOverview(): { data: UnitProgress[] | undefined; isPending: boolean; error: Error | null } {
  const { completed, demo, isPending, error } = useCompletedSet();
  const units = useMemo(() => (completed ? unitProgress(completed, { demo }) : undefined), [completed, demo]);
  return { data: units, isPending, error };
}
