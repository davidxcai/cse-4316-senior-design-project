# Domain: curriculum, progress, streak

Pure TypeScript with no React, network or storage. Home and the Learn page get everything they show about
progress from these three modules, applied to the `lesson_completions` rows.

## curriculum.ts

`UNITS` is transcribed from curriculum.md "## Unit lesson plans" (vocabulary track only; M2 sentence work isn't
modeled).

**Current status (2026-11-29): only Unit 1 ships.** `UNITS` holds Unit 1 of the 10-unit plan alone: 1.1 Greetings
(6 signs), 1.2 Letters A–E, 1.3 Meeting Someone (7 signs), 1.4 Numbers 1–10 and `1.quiz` (all 28 items, sampled).
`REVIEWS` is empty. Units 2–10 aren't ported yet. The `units-2-6` branch still follows the old 6-unit plan, so the
Unit 2–6 notes below describe that branch.

**Demo unit (2026-11-30):** `DEMO_UNIT` (id 99, "Look-alikes") holds only look-alike letters and numbers, to show
the recognizer's edge cases: 99.1 M·N·S, 99.2 A·E·S·T, 99.3 R·U·V·K, 99.4 I·J·D·Z, 99.5 6–9, 99.6 V/2·W/6·F/9, and
`99.quiz`. It is not in `UNITS`, so it is outside the course order (`withSkipped`, `ALL_ITEMS`, unlocking).
`unitProgress` appends it only in demo mode; otherwise its unit page is not found and its lessons are locked. Opening
it doesn't move `skipped_to`, and `resumeTarget` skips it. Home always shows it (last) in demo mode. Its completions
are real `lesson_completions` rows (ids fit the format check), so they count toward the streak like any lesson.

**Id reuse (2026-11-29):** the Unit 1 rework reused ids 1.2–1.4 for new content (1.2 was Alphabet, 1.3 Numbers,
1.4 Shapes & Colors). This broke the rule below once, before launch. Migration
`20261129120000_clear_old_unit1_progress.sql` deletes all Unit 1 completions and resume points (and weak signs for
items that left Unit 1), so no old row counts for the new lessons. Unit 1 can be finished end to end (checked by simulating every row in both modes; see
lessonPlan.md for the one camera-mode gap).

Each unit's rows are its lessons, then a **Unit Quiz** (`N.quiz`, every unit, L.6), then a review
checkpoint where the curriculum puts one (L.7): `2.review` (Review A, units 1–2), `4.review` (Review B, 3–4),
`5.final` (Final Review, 1–5). Quiz and review items are the deduplicated union of the covered lessons' items.
They mix letters and digits, so the lesson page must split them before building an `allowed` list (see
src/recognition/README.md).

Ids are the persisted key in `lesson_completions.lesson_id`. **Never rename an id** once users have completions
against it. Add new rows with new ids instead. The DB only checks the id format, so adding lessons needs no migration.

`minutes` = `MINUTES_PER_LESSON` (5) × row count. That's a guess, to be tuned once real sessions are timed.

Mapping choices:
- Ranges are expanded: `1–10`, `11–29`, `30–66`, `67–100` become number items, and `MONDAY–SUNDAY` becomes the
  seven day signs.
- Letters are taught in alphabetical chunks split at the motion letters (A–E, F–J, K–O, P–T, U–Z), one per unit
  in Units 1–5, so look-alike letters land in different lessons.
- 2.1 "SIGN (ASL)" becomes two signs, `SIGN` and `ASL`. The recognition README tracks ASL as its own sign
  (it isn't in any dataset).
- 2.4 "double letters" is a skill, not an item, so it adds nothing beyond D G H K P Q R U V.
- 4.3 pairs that are one sign in ASL use one gloss: I/ME → `ME`, HE/SHE → `HE`, HIS/HER → `HIS`. These match the
  ASL Citizen labels the recognizer would alias.
- 3.4, 4.4 and 5.4 add the letters they list (Z P Q Y, J, G H) after their other items.
- 6.1 items are empty (TODO: pick the unit story). 6.2 is M2 grammar and carries only its culture note in M1.
  Unit 6 still gets a quiz row so every unit has the same shape. Its quiz is empty for now.
- Glosses keep curriculum.md spelling (`THANK-YOU`, `DON'T-LIKE`, `NOT-YET`, `DORM`, `BIKE`). Recognition
  normalizes and aliases them. Nothing here filters by `isRecognizable`. That's the lesson page's job.
- Titles are shortened for row display ("Meeting Someone", "Letters A–E").

## progress.ts

`unitProgress(completedIds)` gives one entry per unit, in order:
- A unit is **completed** when every row (lessons + quiz + review) has at least one completion. Otherwise it is
  **in-progress** if some rows are done, or **not-started** if none are.
- **Locked** [5.11]: unit 1 is always open, and unit N opens when unit N-1 is completed. A unit that already has
  completions is also treated as open. That way, adding a row to an earlier unit later can't re-lock work the user
  has done. Unit 6 (optional) unlocks after 5 and blocks nothing, because it's last.
- `percent` is rounded down, so 100 means done.
- `currentLessonId` is the first row not yet done in an open, unfinished unit. That row is also the in-unit
  unlocking point for L.5: rows before it are done, rows after it are locked.

`lessonRowStatuses(unitProgress, completed)` gives the per-row status inside a unit (done / current / available /
locked) for the Unit page and the lesson lock check. See hooks/useLessonSession.md.

`resumeTarget` returns the first open, unfinished unit, or null when every unit is complete.

## streak.ts

A **local** calendar day counts if it has ≥1 completion [7.4]. Day keys are `YYYY-MM-DD` in the browser's time
zone, built from y/m/d, so DST shifts can't skip or repeat a day.
- `current` is the run ending today, or ending yesterday if nothing is done today yet. That way the streak
  doesn't show 0 all morning.
- `best` is the longest run of consecutive days ever (always ≥ current).
- `week` is Monday–Sunday of the current week, with `isToday`/`isFuture` for the strip.

Times come from the server's `completed_at` (the client can't set it), so a streak can't be backdated. A user who
changes time zone may see a day boundary move. That's accepted.

## Lesson modules

`lessonPlan.ts` and `lessonSession.ts` (see lessonPlan.md), plus `signContent.ts`, `cultureNotes.ts` and
`signClips.ts` (see signContent.md). `Lesson.culture` comes from cultureNotes.ts. `findUnit` and `ALL_ITEMS` (the
course-wide Recognize distractor pool) are in curriculum.ts.
