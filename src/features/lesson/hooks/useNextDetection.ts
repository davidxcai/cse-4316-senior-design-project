import { useEffect, useRef, useState } from "react";
import type { SignCamera } from "../../../hooks/useSignCamera";
import { nextItem, type AttemptPhase } from "../../../recognition";

/** How long a rejected "NEXT" verdict pauses before the detector listens again. */
const FEEDBACK_MS = 900;

type Args = {
  camera: SignCamera;
  /** true once the current word is complete and Next is unlocked; arms the detector */
  enabled: boolean;
  onNext: () => void;
};

/**
 * Listens for the "NEXT" command sign once the learner can proceed. Runs the shared recognizer's attempt loop
 * against `nextItem` (the NEXT/OTHER detector) while `enabled`; a correct NEXT calls `onNext` (which advances
 * the lesson). The word itself is never judged here, so signing NEXT before the word is complete does nothing.
 *
 * Mutually exclusive with `useSignAttempts` via `enabled`: when this arms, the item's attempt loop has already
 * stopped, so only one attempt runs at a time.
 */
export function useNextDetection({ camera, enabled, onNext }: Args) {
  const { status, attempt } = camera;
  const [phase, setPhase] = useState<AttemptPhase | null>(null);
  const [round, setRound] = useState(0);
  // latest callback lives in a ref so a new object for the same item never restarts a clip mid-recording
  const onNextRef = useRef(onNext);
  useEffect(() => {
    onNextRef.current = onNext;
  });

  useEffect(() => {
    if (status !== "ready" || !enabled) return;
    const ac = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    attempt({ expect: nextItem, allowed: [] }, { signal: ac.signal, onPhase: setPhase })
      .then((r) => {
        setPhase(null);
        if (r.verdict === "correct") {
          onNextRef.current();
          return; // onNext advances the lesson, which flips `enabled` off and cleans up below
        }
        timer = setTimeout(() => setRound((n) => n + 1), FEEDBACK_MS);
      })
      .catch((e: unknown) => {
        if ((e as Error).name !== "AbortError") throw e;
      });
    return () => {
      ac.abort();
      clearTimeout(timer);
      setPhase(null);
    };
  }, [status, enabled, round, attempt]);

  return { phase };
}
