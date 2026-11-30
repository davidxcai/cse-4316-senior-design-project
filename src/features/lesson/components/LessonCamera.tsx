import { IconPlayerPlay } from "@tabler/icons-react";
import CameraView from "../../../components/signing/CameraView";
import type { AttemptVerdict } from "../../../domain/lessonSession";
import type { SignCamera } from "../../../hooks/useSignCamera";
import type { AttemptPhase, AttemptReason } from "../../../recognition";

type Props = {
  camera: SignCamera;
  phase: AttemptPhase | null;
  verdict: AttemptVerdict | null;
  /** why the last attempt was rejected, so the learner knows what to fix */
  reason?: AttemptReason;
  /** switch the lesson to the watch layout */
  onWatch: () => void;
};

/**
 * CameraView as lessons use it. A miss shows the neutral try-again icon, never ✗: lessons only reinforce
 * successes. A rejection also shows its reason (no-hand / not recognized / not clear). A camera error offers
 * Watch, which continues the lesson without the camera.
 */
export default function LessonCamera({ camera, phase, verdict, reason, onWatch }: Props) {
  return (
    <CameraView
      camera={camera}
      phase={phase}
      verdict={verdict === "wrong" ? "rejected" : verdict}
      reason={reason}
      errorAction={
        <button type="button" className="btn btn-ghost" onClick={onWatch}>
          <IconPlayerPlay size={20} />
          Watch
        </button>
      }
    />
  );
}
