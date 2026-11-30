import { IconArrowRight, IconCircle, IconCircleCheckFilled } from "@tabler/icons-react";
import SignVideo from "../../../components/signing/SignVideo";
import type { LearnTask } from "../../../domain/lessonPlan";
import { LEARN_REPS, type AttemptVerdict } from "../../../domain/lessonSession";
import { signInfo } from "../../../domain/signContent";
import { useSignCamera } from "../../../hooks/useSignCamera";
import { useNextDetection } from "../hooks/useNextDetection";
import { useSignAttempts } from "../hooks/useSignAttempts";
import DetectedLabel from "./DetectedLabel";
import LessonCamera from "./LessonCamera";
import SignCaption from "./SignCaption";

type Props = {
  task: LearnTask;
  /** correct signs so far on this card */
  reps: number;
  canNext: boolean;
  onNext: () => void;
  onResult: (verdict: AttemptVerdict) => void;
  onWatch: () => void;
  /** demo unit: show the model's raw read under the camera */
  showDetected?: boolean;
};

/**
 * Watch the clip and sign along: reference video beside the camera, caption, and one dot per correct sign
 * (LEARN_REPS unlock the frame's Next). A card without a recognizer is watch-only; the camera stays mounted but
 * hidden so its stream survives. Mounted once per Learn step, not per card, so the camera keeps running between signs.
 *
 * Once the card reaches LEARN_REPS and Next unlocks, the camera switches to the NEXT command detector: the learner
 * can sign NEXT to continue instead of clicking the button. NEXT is never judged before the word is learned.
 */
export default function LearnStep({ task, reps, canNext, onNext, onResult, onWatch, showDetected = false }: Props) {
  const camera = useSignCamera();
  const { item, allowed } = task;
  const watchOnly = allowed === null;
  const awaitingNext = !watchOnly && canNext && reps >= LEARN_REPS;
  const { phase, verdict, reason, detected } = useSignAttempts({
    camera,
    task: allowed ? { item, allowed } : null,
    active: !awaitingNext,
    onResult,
  });
  const { phase: nextPhase } = useNextDetection({ camera, enabled: awaitingNext, onNext });

  return (
    <div className="flex w-full flex-col items-center gap-4">
      <div className={`grid w-full items-start gap-4 ${watchOnly ? "max-w-2xl" : "md:grid-cols-2"}`}>
        <SignVideo clip={signInfo(item).clip} className="w-full" />
        <div className={watchOnly ? "hidden" : "flex flex-col gap-2"}>
          <LessonCamera camera={camera} phase={awaitingNext ? nextPhase : phase} verdict={verdict} reason={reason} onWatch={onWatch} />
          {showDetected && <DetectedLabel detected={detected} />}
        </div>
      </div>
      <SignCaption item={item} />
      {!watchOnly && (
        <div className="flex gap-1 text-success" aria-label={`${Math.min(reps, LEARN_REPS)}/${LEARN_REPS}`}>
          {Array.from({ length: LEARN_REPS }, (_, i) =>
            i < reps ? <IconCircleCheckFilled key={i} size={28} aria-hidden /> : <IconCircle key={i} size={28} className="text-base-content/30" aria-hidden />,
          )}
        </div>
      )}
      {awaitingNext && (
        <p className="flex items-center gap-2 text-base-content/70" role="status">
          <IconArrowRight size={18} aria-hidden />
          Sign NEXT to continue
        </p>
      )}
    </div>
  );
}
