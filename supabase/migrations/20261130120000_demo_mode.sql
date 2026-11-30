-- Demo mode (per account): while on, every unit, lesson, step and item is open, so testers can jump straight to
-- e.g. Unit 1.3, word 3 without resetting progress.
--
-- skipped_to: the last lesson opened in demo mode. Every lesson before it (course order, src/domain/curriculum.ts)
-- counts as done, so turning demo mode off "locks" the account at that point. Derived client-side
-- (src/domain/progress.ts withSkipped); no completion rows are written, so streaks aren't faked.

alter table public.profiles
  add column demo_mode boolean not null default false,
  add column skipped_to text
    constraint profiles_skipped_to_format
      check (skipped_to is null or (char_length(skipped_to) <= 16 and skipped_to ~ '^[1-9][0-9]?\.([1-9][0-9]?|quiz|review|final)$'));

grant update (demo_mode, skipped_to) on table public.profiles to authenticated;

-- reset_progress() now also forgets the skip point, so a reset really starts from Unit 1.
create or replace function public.reset_progress()
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := auth.uid();
begin
  if v_uid is null then
    raise exception 'Not signed in' using errcode = '42501';
  end if;
  delete from public.lesson_completions where user_id = v_uid;
  delete from public.lesson_progress where user_id = v_uid;
  delete from public.weak_signs where user_id = v_uid;
  update public.profiles set skipped_to = null where id = v_uid;
end;
$$;

revoke execute on function public.reset_progress() from public, anon;
grant execute on function public.reset_progress() to authenticated;
