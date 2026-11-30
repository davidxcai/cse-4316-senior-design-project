import { IconBook2, IconHandStop, IconListCheck, IconPlayerPlay, IconWorld, type Icon } from "@tabler/icons-react";
import type { Step } from "../../../domain/lessonPlan";

const STEPS: Record<Step["kind"], { label: string; icon: Icon }> = {
  learn: { label: "Learn", icon: IconBook2 },
  watch: { label: "Watch", icon: IconPlayerPlay },
  recognize: { label: "Recognize", icon: IconListCheck },
  sign: { label: "Sign", icon: IconHandStop },
  culture: { label: "Culture", icon: IconWorld },
};

/** daisyUI steps over the plan's actual steps [S.2]. With `onSelect` (demo mode) each step is clickable. */
export default function StepIndicator({ steps, current, onSelect }: { steps: Step[]; current: number; onSelect?: (index: number) => void }) {
  return (
    <ul className="steps w-full">
      {steps.map((step, i) => {
        const { label, icon: StepIcon } = STEPS[step.kind];
        const select = onSelect && (() => onSelect(i));
        return (
          <li
            key={step.kind}
            className={`step ${i <= current ? "step-primary" : ""} ${select ? "cursor-pointer" : ""}`}
            aria-current={i === current ? "step" : undefined}
            role={select ? "button" : undefined}
            tabIndex={select ? 0 : undefined}
            onClick={select}
            onKeyDown={select && ((e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), select()))}
          >
            <span className="step-icon">
              <StepIcon size={16} aria-hidden />
            </span>
            {label}
          </li>
        );
      })}
    </ul>
  );
}
