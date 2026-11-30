# Movement signs & Unit 1 data gaps — handoff

**Date:** 2026-11-28 · **Author:** (two sessions, same day) · **Read this first** if you're picking up work on
Unit 1's recognition data (numbers 10–15, letters J/Z, and the "thin data" items).

> **Update (2026-11-28, session 2):** numbers 12–15 are now trained. This session found the missing source
> (signasl.org serves its dictionary videos as direct `media.signbsl.com` mp4s), downloaded 49 clips for 10–15,
> and retrained `number_motion.onnx` from 3 → 7 classes (`TEN`..`FIFTEEN` + `OTHER`). TEN is strengthened; 12–15 are
> trained but do **not** generalize to a new signer (held-out ASL-Signbank clips are rejected) — a data-scarcity
> limit. See "Results and caveats" and "Remaining work". Everything below reflects the post-update state.

## TL;DR

The previous session found and added training data for the two Unit 1 items that had **no recognizer at
all** (numbers 10–15 and the moving letters J/Z), as two **additive** sequence models. The existing
`sign_gru.onnx` (unit 1–2 signs) and `handshape.onnx` (letters/digits 0–9) were **not touched**, so their
accuracy is unchanged.

| Model | Labels | Covers | Status |
| --- | --- | --- | --- |
| `sign_gru.onnx` | 100 sign glosses | unit 1–2 signs | unchanged (existing) |
| `handshape.onnx` | A–Z, 1–9 | static letters + digits 0–9 | unchanged (existing) |
| `number_motion.onnx` | `TEN`, `ELEVEN`, `TWELVE`, `THIRTEEN`, `FOURTEEN`, `FIFTEEN`, `OTHER` | numbers 10–15 | **new** (2026-11-28 retrain) |
| `motion_letters.onnx` | `J`, `Z`, `OTHER` | moving letters J, Z | **new** (replaces a rule) |

Numbers 10–15 are all covered now. 12–15 come from signasl.org dictionary clips (thin, see caveats).

## Absolute paths (hardcoded — won't work on another machine)

These are all on the external SSD. Any fresh checkout on a different machine must edit these constants in
the scripts below (they were changed from `/tmp`-style defaults for this machine).

- **ASL Citizen** (clean license, Microsoft Research, non-commercial): `/Volumes/Extreme SSD/ASL_Citizen.zip/ASL_Citizen/`
  - `splits/{train,val,test}.csv`, `videos/` (83,399 flat mp4, named `<id>-<GLOSS>.mp4`)
  - "numbers" collection has ZERO…NINE, **ELEVEN**, HUNDRED, NUMBERS, COUNT — **no FIVE, no TEN, no TWELVE+**.
  - `alphabet` collection has only ALPHABET / FINGERSPELLING / FINGERSPELL (word signs, not letters A–Z).
- **ASL-HG** (static stills, 10 signers × 100 frames): `/Volumes/Extreme SSD/senior-design-asl/ASL-HG/extracted_raw/asl_dataset/`
  - Extracted once into `/Volumes/Extreme SSD/senior-design-asl/handshape/asl_hg.npz` (A–Z, 0–9).
  - Note: its 1–4 are **palm-out** (dropped from handshape training), 0 is two-handed (dropped), 5 is kept (open hand).
- **SignAlphaSet** (dynamic alphabet videos, 10–20 clips/letter, **1–2 signers**):
  `/Volumes/Extreme SSD/senior-design-asl/SignAlphaSet/extracted/ASL_dynamic/<A-Z>/*.avi` (+ HELLO/NO/SORRY/THANKYOU/YES)
- **WLASL-letters-numbers** (scraped, **no consent**; formerly validation-only): `/Volumes/Extreme SSD/senior-design-asl/WLASL-letters-numbers/`
  - `videos/` = 74 mp4 (letters A–Z minus C/L/X/Y/Z, numbers zero–ten), `wlasl_letter_number_instances.json` = 250 instances with urls/signers/splits.
- **signasl.org dictionary clips** (scraped dictionary/CDN mp4s, **no consent**; added 2026-11-28):
  `/Volumes/Extreme SSD/senior-design-asl/signasl-numbers/` — 49 mp4 named `<gloss>__<source>_<n>.mp4` (ten 8, eleven 8,
  twelve 9, thirteen 8, fourteen 8, fifteen 8). Sources: `signbank` (Yale ASL Signbank, native signer), `aslsearch`,
  `tsd` (Texas School for the Deaf ×2), `aslbricks`/`sls` (ten only), `yt` (re-hosted YouTube mirrors, several are the
  MS-ASL/WLASL videos that are dead on YouTube itself). Downloaded with `download_signasl_numbers.sh` (in
  `senior-design-asl/`), URLs scraped from `signasl.org/sign/<word>`'s `media.signbsl.com` links.
- **ChicagoFSWild** (scraped YouTube fingerspelling): `/Volumes/Extreme SSD/senior-design-asl/ChicagoFSWild/` — **not used** (continuous fingerspelling, not isolated letters).
- **Landmarks output** (one `.npz` per clip, `hands/pose/face/blend`): `/Volumes/Extreme SSD/asl-landmarks/`
- **Motion-eval landmarks** (browser `Frame` format, 302 clips A–Z): `/Volumes/Extreme SSD/senior-design-asl/motion-eval/landmarks.json`

Python env: `ml/.venv` (Python 3.14, `torch` with `mps`, `mediapipe`, `onnxruntime`, `cv2`).

## What was added (scripts in `ml/`)

| Script | Purpose |
| --- | --- |
| `make_motion_manifests.py` | writes `data/motion_numbers.csv` (ELEVEN 30 citizen + TEN 3 wlasl + 49 signasl) and `data/motion_letters.csv` (A–Z, 302 clips) |
| `extract_motion.py` | extracts manifest videos → `asl-landmarks/<video>.npz` (reuses `extract.py`'s landmarkers/format) |
| `train_motion_numbers.py` | trains `SignGRU` on {TEN..FIFTEEN, OTHER=static digits} → `runs/motion_numbers/best.pt` |
| `train_motion_letters.py` | converts `motion-eval/landmarks.json` → npz, trains on {J, Z, OTHER=24 letters} → `runs/motion_letters/best.pt` |
| `export_motion.py` | exports both checkpoints → `../public/model/{number_motion,motion_letters}.{onnx,labels.json}` |

The `data/*.csv` and `runs/*/best.pt` are gitignored (licensed/scraped data). The scripts are the source of truth;
the exported ONNX + labels.json in `public/model/` are what the app loads and should be committed.

### Reproduce (from `ml/`)

```bash
.venv/bin/python make_motion_manifests.py
.venv/bin/python extract_motion.py 6 data/motion_numbers.csv      # ELEVEN + TEN + signasl landmarks
# (motion_letters landmarks already exist in motion-eval/landmarks.json, re-extracted from it)
.venv/bin/python train_motion_numbers.py --epochs 120 --export
.venv/bin/python train_motion_letters.py --epochs 150 --export
# or, from saved checkpoints: .venv/bin/python export_motion.py
```

## How the models work

Both new models use the **same `[T=64, 256]` input as the sign model** (`ml/dataset.py` → `src/lib/preprocess.ts`,
hands-only, body-normalized by shoulders, velocity appended). So they load through the same ONNX path
(`src/lib/signModel.ts` `loadSequenceModel`) — no new preprocessing code.

The `OTHER` class is the reject signal: in `decideSign`, the allowed candidates are only the real classes
(`TEN`..`FIFTEEN`, or `J`/`Z`), so a static digit/letter (or garbage) piles probability onto `OTHER`, whose mass
is "out of set". Decision config is `MOTION_DECISION_DEFAULTS = { temperature: 1, minAllowedMass: 0.4, minShare: 0.5 }`
in `src/recognition/decide.ts`.

TS dispatch (`src/recognition/recognizer.ts` `judge()`):
1. `motionLetterOf(expect)` (J/Z) → `motion_letters` model.
2. `numberMotionLabelOf(expect)` (10–15) → `number_motion` model.
3. other letters + digits 0–9 → `handshape` model (unchanged).
4. signs → `sign` model (unchanged).

`src/recognition/vocab.ts` gained `numberMotionLabelOf` (maps value → number word via `NUMBER_WORDS`, gated on
the shipped `number_motion_labels.json`) and `motionLettersLabels`; `isRecognizable` now returns true for J/Z via
the motion model and for numbers 10–15. `src/lib/fingerspell/motionLetters.ts` is **superseded** (kept only for the
`MotionLetter` type and `scripts/eval-motion.ts`); `checkMotionLetter` is no longer called by the app.

## Results (held-out clips) and caveats

- **J / Z**: 100% / 100% accepted; ~1% of static letters accepted as J/Z (I→J, D→Z).
- **Numbers 10–15** (7-class retrain, 2026-11-28; held-out clips = citizen ELEVEN + 1 signasl hold-out per new class):
  - **ELEVEN (11)**: 10/12 held-out citizen clips (83%, down from 93% under the old 3-class task — the added
    TWELVE–FIFTEEN classes plus flick-vs-held ambiguity account for the drop). **TEN (10)**: 2/2 held-out, 2/2 val
    (strengthened from 1 train clip to 7).
  - **TWELVE/THIRTEEN/FOURTEEN/FIFTEEN (12–15)**: trained on signasl.org dictionary clips (6–7 train each), but the
    single held-out ASL-Signbank clip per class is classified **OTHER** (0/4) — the model does not yet generalize to
    a new signer for 12–15. In-pool val (TS-D clips) 3/4, with a TWELVE↔FOURTEEN confusion. This is a data-scarcity
    limit (a few scraped clips/class), not a plumbing limit.
  - **Static-digit rejection**: 95.1% of held-out static digits predicted OTHER (up from 94%).
- **Caveats (important)**:
  - SignAlphaSet is 1–2 signers and WLASL/signasl are scraped/no-consent, so J/Z and 12–15 numbers are **optimistic**
    (same caveat as the handshape model's "92% on stills"). 12–15 in particular need our own recorded clips
    (Phase 8) to generalize.
  - The numbers model confuses a held "1" (ONE) with ELEVEN's end pose, and TWELVE with FOURTEEN (both are
    bent-hand flicks). More movement-number data would fix both.
  - ONNX export uses the legacy TorchScript path with a batch-size-1 GRU warning; harmless for this fixed-shape use.

## Remaining work (in priority order)

1. **Strengthen 12–15** — the current 6–7 scraped signasl clips/class generalize poorly to a new signer. The real fix
   is **recording our own clips** (notes.md Phase 8) for TWELVE–FIFTEEN. The model/label plumbing already accepts
   them; only data is missing.
2. **"Incomplete" items the previous session did not touch** (they are *working*, just thin):
   - **Number 5**: ASL-HG photos only; WLASL `five` (3 on disk, 7 in json) could add a fluent-signer check.
   - **Numbers 1–4**: ASL Citizen videos only; WLASL has one/two/three/four (3–4 each).
   - **Letters A–Z**: ASL-HG photos only; SignAlphaSet/WLASL have video frames.
   These require **retraining `handshape.onnx`**, which would touch the 99.3% digits / 92% letters numbers — do it
   only if asked, and re-run `ml/handshape/eval_thresholds.py` to confirm no regression before exporting.
3. **Signs with few clips** (MY 13, SAME1 13, DEAF2 10, etc.) — no additional on-disk source; needs a new dataset.

## Gotchas for the next session

- **Git state is three layers deep.** `git status` shows a mix, and none of it is committed yet:
  - **Movement-sign work (this + prior session, same day)** — the `ml/` scripts (`make_motion_manifests.py`,
    `extract_motion.py`, `train_motion_numbers.py`, `train_motion_letters.py`, `export_motion.py`, this
    `motion-signs.md`) and the model artifacts `public/model/{number_motion,motion_letters}.{onnx,labels.json}` are
    **untracked**. The ONNX/labels.json are imported at build time (`vocab.ts`), so a fresh clone **fails to build
    without them** — they must be `git add`ed (and committed) as a unit with the scripts. Tracked-but-uncommitted:
    `src/recognition/{recognizer,types,decide,vocab}.ts`, `src/recognition/README.md`, `src/lib/signModel.ts`,
    `src/lib/fingerspell/motionLetters.ts`, `notes.md`.
  - **Unrelated pre-existing changes (not part of this work — leave alone):** `.gitignore`, `src/domain/*`,
    `src/features/devtest/*`, `src/routeTree.gen.ts`, `src/routes/dev/test.tsx`, `src/lib/fingerspell/handshape.ts`,
    `.tanstack/`, `dev-data/`, `reference/*.pdf`, and stray `ml/runs/*.log` / `ml/handshape/*.out` files.
- `ml/.gitignore` = `.venv/ data/ models/ __pycache__/ runs/*/*.pt`. Keep new checkpoints at `runs/<name>/best.pt`
  (not `runs/<name>.pt`) or they won't be ignored. The `data/*.csv`, `runs/*/best.pt`, and the signasl/WLASL/SignAlphaSet
  source videos are licensed/scraped and stay out of git; only the exported ONNX + labels.json in `public/model/` are
  committed.
- `make_motion_manifests.py` filters SignAlphaSet dirs by exact single-char membership — a bare `x in "ABC…"` would
  accidentally include the two-letter word-sign dir "NO" as a substring; that bug is already avoided.
- The landmark cache is keyed by the video filename **stem** (`asl-landmarks/<stem>.npz`), so every manifest video
  must have a globally unique stem. signasl clips are named `<gloss>__<source>_<n>.mp4` for exactly this reason; if
  you re-download, don't flatten them to bare `<source>_<n>.mp4` (I did once and the glosses overwrote each other).
- `ml/eval_lessons.py` and `ml/handshape/eval_thresholds.py` still reproduce the existing models' numbers; they are
  unaffected by this work.
