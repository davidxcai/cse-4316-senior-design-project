import { IconLockOpen } from "@tabler/icons-react";
import { useAuth } from "../../../hooks/useAuth";
import { useUpdateProfile } from "../hooks/useUpdateProfile";
import SaveError from "./SaveError";
import SettingRow from "./SettingRow";

/**
 * Demo mode: unlocks every unit, lesson, step and item. Turning it off keeps the account at the last lesson opened
 * in demo mode (profiles.skipped_to); lessons before it count as done.
 */
export default function DemoToggle() {
  const { user } = useAuth();
  const { mutate, isPending, isError, variables } = useUpdateProfile();
  if (!user) return null;
  const checked = isPending && variables?.demoMode !== undefined ? variables.demoMode : user.demoMode;
  return (
    <div className="flex flex-col gap-2">
      <SettingRow Icon={IconLockOpen} label="Demo">
        <input
          type="checkbox"
          className="toggle toggle-primary"
          checked={checked}
          disabled={isPending}
          onChange={(e) => mutate({ demoMode: e.target.checked })}
        />
      </SettingRow>
      {isError && <SaveError />}
    </div>
  );
}
