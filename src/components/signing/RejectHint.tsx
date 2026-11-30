import { IconCircleOff, IconHandOff, IconQuestionMark } from "@tabler/icons-react";
import type { AttemptReason } from "../../recognition";

const HINTS: Record<AttemptReason, { icon: typeof IconCircleOff; label: string }> = {
  "no-hand": { icon: IconHandOff, label: "Show hand" },
  "out-of-set": { icon: IconCircleOff, label: "Not recognized" },
  unsure: { icon: IconQuestionMark, label: "Not clear" },
};

/** Why a sign wasn't accepted (the recognizer's `reason`), shown only on rejection so the learner knows what to fix. */
export default function RejectHint({ reason }: { reason: AttemptReason }) {
  const { icon: Icon, label } = HINTS[reason];
  return (
    <div className="flex items-center gap-2 rounded-box bg-base-100/80 px-3 py-1 text-sm" role="status">
      <Icon size={16} aria-hidden />
      {label}
    </div>
  );
}
