/** Unit status, unlocking and resume target, derived from the set of completed lesson ids. Pure. See domain.md. */
import { DEMO_UNIT, UNITS, type Unit } from "./curriculum";

export type UnitStatus = "completed" | "in-progress" | "not-started" | "locked";

export type UnitProgress = {
  unit: Unit;
  status: UnitStatus;
  /** rows (lessons + quiz + review) with at least one completion */
  done: number;
  total: number;
  /** 0–100, rounded down so a unit never shows 100 until it is complete */
  percent: number;
  /** first row not done, in an unlocked unit; null when locked or completed */
  currentLessonId: string | null;
};

/** `demo`: demo mode, nothing is locked. */
export type ProgressOptions = { demo?: boolean };

/** Course order of every row id ('1.1', …, '1.quiz', '2.1', …). */
const LESSON_ORDER: readonly string[] = UNITS.flatMap((u) => u.lessons.map((l) => l.id));

/**
 * Demo mode's lock-in point: every row before `skippedTo` (course order) counts as done, on top of real completions.
 * An unknown or null id adds nothing.
 */
export function withSkipped(completed: ReadonlySet<string>, skippedTo: string | null): ReadonlySet<string> {
  const end = skippedTo ? LESSON_ORDER.indexOf(skippedTo) : -1;
  return end <= 0 ? completed : new Set([...completed, ...LESSON_ORDER.slice(0, end)]);
}

/**
 * Sequential unlocking [5.11]: unit 1 is always open; unit N opens once unit N-1 is completed.
 * A unit that already has completions also counts as open, so adding a lesson to an earlier unit
 * never re-locks work the user has already done.
 */
export function unitProgress(completed: ReadonlySet<string>, { demo = false }: ProgressOptions = {}): UnitProgress[] {
  let previousCompleted = true;
  // DEMO_UNIT exists only in demo mode: appended last (always open), absent otherwise, so its lessons count as locked.
  return (demo ? [...UNITS, DEMO_UNIT] : UNITS).map((unit) => {
    const total = unit.lessons.length;
    const done = unit.lessons.filter((l) => completed.has(l.id)).length;
    const isComplete = done === total;
    const unlocked = demo || previousCompleted || done > 0;
    previousCompleted = isComplete;

    const status: UnitStatus =
      !unlocked ? "locked" : isComplete ? "completed" : done > 0 ? "in-progress" : "not-started";
    const currentLessonId =
      unlocked && !isComplete ? (unit.lessons.find((l) => !completed.has(l.id))?.id ?? null) : null;

    return {
      unit,
      status,
      done,
      total,
      percent: total === 0 ? 0 : Math.floor((done / total) * 100),
      currentLessonId,
    };
  });
}

/** The first unlocked, unfinished unit and its current lesson; null when everything is done. */
export function resumeTarget(units: UnitProgress[]): { unitId: number; lessonId: string } | null {
  const next = units.find((u) => !u.unit.demo && u.status !== "locked" && u.status !== "completed" && u.currentLessonId);
  return next?.currentLessonId ? { unitId: next.unit.id, lessonId: next.currentLessonId } : null;
}

export type LessonRowStatus = "done" | "current" | "available" | "locked";

/**
 * Row statuses inside one unit [L.4–5, L.8]. A row unlocks when the row before it is done (the first row is open
 * whenever the unit is). 'current' = the first unlocked row that isn't done; other unlocked, not-done rows (gaps
 * left by rows added later) are 'available'. Done rows stay reopenable. A locked unit locks every row. In demo mode
 * no row is locked.
 */
export function lessonRowStatuses(
  progress: UnitProgress,
  completed: ReadonlySet<string>,
  { demo = false }: ProgressOptions = {},
): LessonRowStatus[] {
  if (progress.status === "locked") return progress.unit.lessons.map(() => "locked");
  let currentTaken = false;
  return progress.unit.lessons.map((lesson, i, rows): LessonRowStatus => {
    if (completed.has(lesson.id)) return "done";
    const unlocked = demo || i === 0 || completed.has(rows[i - 1].id);
    if (!unlocked) return "locked";
    if (currentTaken) return "available";
    currentTaken = true;
    return "current";
  });
}
