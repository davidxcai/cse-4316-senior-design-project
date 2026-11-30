import { useMemo } from "react";
import { withSkipped } from "../domain/progress";
import { useAuth } from "./useAuth";
import { useCompletions } from "./useCompletions";

/**
 * Ids of done rows for unlocking/progress: real completions plus every row before the demo-mode skip point
 * (`withSkipped`). `demo` = the account's demo mode, which unlocks everything. `completed` is undefined while loading.
 */
export function useCompletedSet(): {
  completed: ReadonlySet<string> | undefined;
  demo: boolean;
  isPending: boolean;
  error: Error | null;
} {
  const { user } = useAuth();
  const { data, isPending, error } = useCompletions();
  const skippedTo = user?.skippedTo ?? null;
  const completed = useMemo(
    () => (data ? withSkipped(new Set(data.map((c) => c.lessonId)), skippedTo) : undefined),
    [data, skippedTo],
  );
  return { completed, demo: !!user?.demoMode, isPending, error };
}
