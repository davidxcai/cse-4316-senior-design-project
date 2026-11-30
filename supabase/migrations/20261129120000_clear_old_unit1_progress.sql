-- One-time cleanup for the Unit 1 rework (curriculum.md, 10-unit plan, 2026-11-29).
--
-- Unit 1 went from 1.1 Greetings / 1.2 Alphabet A–Z / 1.3 Numbers 1–10 / 1.4 Shapes & Colors to
-- 1.1 Greetings / 1.2 Letters A–E / 1.3 Meeting Someone / 1.4 Numbers 1–10. The ids 1.2–1.4 were reused for new
-- content (src/domain/domain.md, "Id reuse"), so old completions would mark the wrong lessons as done, and old
-- resume points would point into a different plan. This clears every Unit 1 row so everyone starts the new
-- Unit 1 fresh. Pre-launch, so only tester data is affected.
--
-- Side effect: streaks are derived from lesson_completions, and Unit 1 is the only shipped unit, so this also
-- resets streak history.
--
-- Runs as the migration owner, so RLS and the client's missing DELETE grant on lesson_completions don't apply.
-- LIKE '1.%' matches '1.1'…'1.4' and '1.quiz' but not '10.1' ('.' is a literal in LIKE).

delete from public.lesson_completions where lesson_id like '1.%';
delete from public.lesson_progress where lesson_id like '1.%';

-- Weak signs for items that left Unit 1 (letters F–Z, shapes & colors). No shipped lesson teaches them now, so
-- Practice Weak mode shouldn't drill them. They come back naturally once Units 2–5 ship and are missed again.
-- Kept: letters A–E, numbers, and the Greetings / Meeting Someone signs, which are all still in Unit 1.
delete from public.weak_signs
where item_key ~ '^letter:[F-Z]$'
   or item_key in (
     'sign:SAME', 'sign:DIFFERENT', 'sign:CIRCLE', 'sign:SQUARE', 'sign:TRIANGLE',
     'sign:RED', 'sign:BLUE', 'sign:GREEN', 'sign:YELLOW', 'sign:BLACK', 'sign:WHITE'
   );
