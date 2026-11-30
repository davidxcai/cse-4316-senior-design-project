import { IconEye } from "@tabler/icons-react";
import { confusableLabels, type AttemptResult } from "../../../recognition";

/**
 * Demo unit only: the model's own top label for the last clip (AttemptResult.detected) and its probability, shown
 * under the camera so testers can see which look-alike it actually read. A dash until the first clip is judged.
 * When the top label belongs to a look-alike family (e.g. V/2), the whole family is shown instead of one member.
 */
export default function DetectedLabel({ detected }: { detected: AttemptResult["detected"] | null }) {
  const family = detected ? confusableLabels(detected.label) : null;
  const label = family && family.length > 1 ? family.join("/") : detected?.label;
  return (
    <p className="flex items-center justify-center gap-2 text-base-content/70" role="status" aria-label="Detected">
      <IconEye size={18} aria-hidden />
      {detected ? (
        <>
          <kbd className="kbd">{label}</kbd>
          <span className="tabular-nums">{Math.round(detected.confidence * 100)}%</span>
        </>
      ) : (
        <span>—</span>
      )}
    </p>
  );
}
