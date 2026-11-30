import { useMemo } from "react";
import { findUnit, type Lesson } from "../domain/curriculum";
import { lessonRowStatuses, unitProgress, type LessonRowStatus, type UnitProgress } from "../domain/progress";
import { useCompletedSet } from "./useCompletedSet";

export type { LessonRowStatus };

export type UnitView = { progress: UnitProgress; rows: { lesson: Lesson; status: LessonRowStatus }[] };

/** Unit page data [L.2–8]: the unit's progress and each row's status. `notFound` = no unit with this id. */
export function useUnit(unitId: number): {
  data: UnitView | undefined;
  isPending: boolean;
  error: Error | null;
  notFound: boolean;
} {
  const { completed, demo, isPending, error } = useCompletedSet();
  const result = useMemo(() => {
    if (!completed) return undefined;
    const progress = unitProgress(completed, { demo }).find((u) => u.unit.id === unitId);
    if (!progress) return undefined;
    const statuses = lessonRowStatuses(progress, completed, { demo });
    return { progress, rows: progress.unit.lessons.map((lesson, i) => ({ lesson, status: statuses[i] })) };
  }, [completed, demo, unitId]);
  // The demo unit doesn't exist outside demo mode. Wait for the profile (completed) before deciding.
  const unit = findUnit(unitId);
  const notFound = !unit || (unit.demo && !!completed && !demo);
  return { data: result, isPending, error, notFound };
}
