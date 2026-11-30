import { queryOptions } from "@tanstack/react-query";
import { supabase } from "./supabase";

export type DominantHand = "left" | "right";

/**
 * `demoMode`: every unit/lesson/step is open. `skippedTo`: last lesson opened in demo mode; lessons before it count as
 * done (domain/progress.ts withSkipped), which is what "locks" the account when demo mode is turned off.
 */
export type Profile = { id: string; name: string; dominantHand: DominantHand; demoMode: boolean; skippedTo: string | null };

export type ProfileUpdate = Partial<Pick<Profile, "name" | "dominantHand" | "demoMode" | "skippedTo">>;

type ProfileRow = { id: string; name: string; dominant_hand: string; demo_mode: boolean; skipped_to: string | null };

const COLUMNS = "id, name, dominant_hand, demo_mode, skipped_to";

function toProfile(row: ProfileRow): Profile {
  return {
    id: row.id,
    name: row.name,
    dominantHand: row.dominant_hand === "left" ? "left" : "right",
    demoMode: row.demo_mode === true,
    skippedTo: row.skipped_to ?? null,
  };
}

/** Returns null when the row doesn't exist (or RLS hides it). */
export async function fetchProfile(userId: string): Promise<Profile | null> {
  const { data, error } = await supabase
    .from("profiles")
    .select(COLUMNS)
    .eq("id", userId)
    .maybeSingle<ProfileRow>();
  if (error) throw error;
  return data ? toProfile(data) : null;
}

/** Only name, dominant_hand, demo_mode and skipped_to are writable (column grants in the migrations). */
export async function updateProfile(userId: string, patch: ProfileUpdate): Promise<Profile> {
  const row: Partial<Omit<ProfileRow, "id">> = {};
  if (patch.name !== undefined) row.name = patch.name.trim();
  if (patch.dominantHand !== undefined) row.dominant_hand = patch.dominantHand;
  if (patch.demoMode !== undefined) row.demo_mode = patch.demoMode;
  if (patch.skippedTo !== undefined) row.skipped_to = patch.skippedTo;

  const { data, error } = await supabase
    .from("profiles")
    .update(row)
    .eq("id", userId)
    .select(COLUMNS)
    .single<ProfileRow>();
  if (error) throw error;
  return toProfile(data);
}

export const profileKeys = {
  all: ["profile"] as const,
  detail: (userId: string) => ["profile", userId] as const,
};

/** Use `profileKeys.detail(userId)` to invalidate after an edit. */
export const profileQueryOptions = (userId: string) =>
  queryOptions({
    queryKey: profileKeys.detail(userId),
    queryFn: () => fetchProfile(userId),
    staleTime: 5 * 60 * 1000,
    // Auth status waits on this query; don't sit through the default 3 retries.
    retry: 1,
  });
