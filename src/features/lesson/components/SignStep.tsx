import { IconArrowRight, IconBulb } from "@tabler/icons-react";
import SignVideo from "../../../components/signing/SignVideo";
import type { SignTask } from "../../../domain/lessonPlan";
import type { AttemptVerdict, SignRecord } from "../../../domain/lessonSession";
import { signInfo } from "../../../domain/signContent";
import { useSignCamera } from "../../../hooks/useSignCamera";
import { useNextDetection } from "../hooks/useNextDetection";
import { useSignAttempts } from "../hooks/useSignAttempts";
import DetectedLabel from "./DetectedLabel";
import LessonCamera from "./LessonCamera";

type Props = {
  task: SignTask;
  record: SignRecord | null;
  canNext: boolean;
  onNext: () => void;
  onResult: (verdict: AttemptVerdict) => void;
  onHint: () => void;
  onWatch: () => void;
  /** demo unit: show the model's raw read under the camera */
  showDetected?: boolean;
};

/**
 * Recall: the word and the camera, with the clip behind Hint [S.15–S.20]. Attempts loop until one is correct; tries
 * are unlimited. The clip also appears once the sign is correct. Mounted once per Sign step, not per task, so the
 * camera keeps running between signs and stops when the step or page is left (useSignCamera).
 *
 * Once the sign is correct and Next is unlocked, the camera switches to the NEXT command detector: the learner can
 * sign NEXT to continue instead of clicking the button. NEXT is never judged before the word is done.
 */
export default function SignStep({ task, record, canNext, onNext, onResult, onHint, onWatch, showDetected = false }: Props) {
  const camera = useSignCamera();
  const done = record?.correct === true;
  const showClip = done || record?.hinted === true;
  const { phase, verdict, reason, detected } = useSignAttempts({ camera, task, active: !done, onResult });
  const awaitingNext = done && canNext;
  const { phase: nextPhase } = useNextDetection({ camera, enabled: awaitingNext, onNext });
  const info = signInfo(task.item);

  return (
    <div className="flex w-full flex-col items-center gap-4">
      <div className={`grid w-full items-start gap-4 ${showClip ? "md:grid-cols-[2fr_1fr]" : "max-w-2xl"}`}>
        <div className="flex flex-col gap-2">
          <LessonCamera camera={camera} phase={awaitingNext ? nextPhase : phase} verdict={verdict ?? (done ? "correct" : null)} reason={reason} onWatch={onWatch} />
          {showDetected && <DetectedLabel detected={detected} />}
        </div>
        {showClip && <SignVideo clip={info.clip} />}
      </div>
      <h2 className="text-3xl font-bold">{info.label}</h2>
      {awaitingNext ? (
        <p className="flex items-center gap-2 text-base-content/70" role="status">
          <IconArrowRight size={18} aria-hidden />
          Sign NEXT to continue
        </p>
      ) : (
        !showClip && (
          <button type="button" className="btn btn-ghost" onClick={onHint}>
            <IconBulb size={20} />
            Hint
          </button>
        )
      )}
    </div>
  );
}
