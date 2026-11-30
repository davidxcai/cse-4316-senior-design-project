# Recognition: what can be judged

`isRecognizable(item)` is the source of truth. Call it at runtime instead of copying the lists below, because
they change whenever the model is retrained. This file explains what it returns today and what will change.

Status as of 2026-11-28 (sign model `unit12_hands`, 100 classes; handshape model from `ml/handshape/train_hs.py`;
movement-sign models `number_motion` and `motion_letters` from `ml/train_motion_*.py`; command-sign model `next`
from `ml/train_next.py`).

## Recognizable now

| Curriculum | Items |
| --- | --- |
| Unit 1 (the only unit shipped on `main`) | **All 28 items**: the 13 signs of 1.1 and 1.3, letters A–E (1.2), numbers 1–10 (1.4). Nothing in Unit 1 is watch-only |
| Unit 2 signs (`units-2-6` branch) | All of them except **ASL** (2.1) |
| Unit 3–5 signs that happen to be in the model | DOG (3.1), TWINS (4.1), THEY, MY, YOUR (4.3), EAT, BREAKFAST, LUNCH, DINNER (5.3), MECHANIC (5.4) |
| Letters | **A–Z**. J and Z use a trained motion classifier (`motion_letters.onnx`); the rest use the handshape model |
| Numbers | **0–15** (0 is scored with the O handshape; 10–15 use the `number_motion` model) |

These signs have two variants, and either one is accepted: DEAF, SAME, WOMAN, WANT, MOVIE, SWIM, RUN.

## NEXT command sign (UI control)

The `NEXT` sign is recognized by its own additive `next.onnx` model (`NEXT`/`OTHER`), not by the curriculum sign
model. It is not a lesson item: when the learner finishes a word and `canNext` unlocks, the lesson's camera switches
from judging the word to judging `NEXT` (`useNextDetection`), and a correct `NEXT` advances the lesson. It is never
judged before the word is complete.

- Data: ASL Citizen `NEXT` (15 train / 3 val / 13 test, multi-signer). Negatives: the Unit 1–2 signs (the false-positive
  risk, since the learner is signing them right before) plus a random spread of other signs.
- Decision: `NEXT` is the only allowed class, so `NEXT_DECISION_DEFAULTS.minAllowedMass` (0.5) is the threshold on
  P(NEXT); `OTHER` is the out-of-set mass. Held-out test: 12/13 NEXT accepted, 2/40 OTHER wrongly accepted (5%) at
  this threshold. 15 train clips — treat as optimistic.

## Not recognizable, and what would change that

**Unit 3–5 signs in ASL Citizen but not trained yet.** These need a retrain (about an hour of extraction and
training). Ask, and name which units to cover first.
- 3.1 LIVE, HOUSE, CITY, ALONE, ROOMMATE, CAT, DORM (as DORMITORY)
- 3.2 BATHROOM, LIBRARY, OFFICE, DOOR, WINDOW, LEFT, RIGHT
- 3.3 CAR, BUS, WALK, TRAIN, DRIVE, WORK, SCHOOL, BIKE (as BICYCLE)
- 4.1 FAMILY, MOTHER, FATHER, PARENTS, SISTER, BROTHER, BABY
- 4.2 GRANDMOTHER, GRANDFATHER, AUNT, UNCLE, COUSIN, MARRIED (as MARRY), DIVORCED (DIVORCE), DIED (DIE)
- 4.3 ME, YOU, HE, WE, HIS, OUR. I = ME, SHE = HE and HER = HIS are the same signs in ASL and would be aliased.
- 5.1 all: MONDAY–SUNDAY, TODAY, TOMORROW, YESTERDAY, WEEK, MORNING, AFTERNOON, NIGHT
- 5.2 CLEAN, WASH, SHOP, FINISH, NOT-YET
- 5.3 SLEEP, STUDY, EXERCISE, ALWAYS, SOMETIMES, NEVER
- 5.4 WORK, DOCTOR, NURSE, LAWYER, BOSS

**Not in any dataset we have.** These stay unrecognizable for M1, so skip Produce:
- ASL (2.1)
- APARTMENT (3.1)
- CLASSROOM, UPSTAIRS (3.2)
- OLDER, YOUNGER (4.1). The base signs OLD and YOUNG exist, but the comparatives are different signs.
- DISHES, LAUNDRY (5.2)
- JOB (5.4)
- Unit 6 story vocabulary (depends on the story)

## Accuracy

Signs (held-out signers, judged per lesson with `allowed` = lesson signs):

- 89% of correct attempts accepted
- 0.3% of other lesson signs, and 1.5% of never-seen signs, wrongly accepted as the target
- Weakest: COOK, READ, TRAVEL, PLEASE, BLUE (about 62–69%), mostly by rejection, which reads as "try again".
  PLEASE (1.1) is in Unit 1; BLUE moved to Unit 4
- Reproduce with `ml/eval_lessons.py`. The thresholds live in `decide.ts`.

Letters and digits (handshape model):

- Digits 0–4 and 6–9, on 144 ASL Citizen clips from held-out fluent signers in a digit lesson: 99.3% correct.
  1–4 are trained on ASL Citizen only, because ASL-HG shows them palm out and fluent signers sign them palm in.
- 5 comes from ASL-HG only and has no fluent-signer check.
- Letters, on held-out ASL-HG signers (stills, not webcam): 92% when compared against every class. The weak pairs
  are R/U, N/M and I/J (76–84%). These numbers come from 10 signers, not from fluent webcam video, so treat them
  as optimistic.
- Confusable letters are graded as a family: any letter in the expected letter's group counts as correct. The current
  groups are M/N and R/U (see `confusables.ts`), derived from the 2026-11-29 cross-validation confusion matrix. A
  fist-letter image-crop CNN (`ml/handshape/train_img.py`) was tried as a replacement but lost to the landmark model
  on held-out signers (0.790 vs 0.931 overall; M 0.528 vs 0.836, N 0.628 vs 0.756), so the groups stay.
- Pairs that are the same handshape (V/2, W/6, O/0) are kept apart only because a lesson allows letters or digits,
  not both. Don't mix letters and digits in one `allowed` list.
- Rejection is tuned per lesson kind (`ml/handshape/eval_thresholds.py`; random signs from other people used as the
  "learner did something else" case). On held-out signers, with confusables folded, per target:
  - letters A–Z: 96.6% accepted, 2.3% of random signs accepted (letter `minShare` 0.3, relaxed 2026-11-29)
  - digits 1–9: 98% accepted, 2.0% of random signs accepted
  - The worst single letter is accepted only ~50% of the time; folding M/N and R/U raises the ambiguous letters,
    but M→E and N→T are one-way confusions that stay wrong. Still on stills, so expect less on webcam.

Movement signs (new, `number_motion` + `motion_letters`; `ml/train_motion_*.py`, decided with
`MOTION_DECISION_DEFAULTS` in `decide.ts`):

- Moving letters J and Z, on held-out clips of SignAlphaSet + WLASL (J 12, Z 10): 100% accepted, ~1% of static
  letters accepted as J/Z (I reads as J, D reads as Z). SignAlphaSet letters are 1–2 signers, so treat as optimistic.
- Movement numbers, on held-out clips (`number_motion`, now 7 classes TEN..FIFTEEN + OTHER): ELEVEN (11) 83%
  accepted (10/12, down from 93% under the old 3-class task); TEN (10) 100% (2/2, strengthened from 1 train clip to
  7); static digits rejected at 95.1%. TWELVE–FIFTEEN (12–15) are trained on signasl.org dictionary clips (6–7
  train clips each) but the single held-out ASL-Signbank clip per class is classified OTHER (0/4), so they do not
  yet generalize to a new signer — this is a data-scarcity limit, not a plumbing limit. In-pool (TS-D clips) 3/4
  correct. Treat 12–15 as optimistic and record our own clips (Phase 8) before relying on them.
