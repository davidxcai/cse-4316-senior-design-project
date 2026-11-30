"""Build the training manifest for the "NEXT" command-sign detector.

   data/next.csv   NEXT (ASL Citizen, multi-signer) + OTHER negatives.

The NEXT sign is a UI command: after a learner finishes a word, they sign NEXT instead of clicking the
button. It is not part of the curriculum, so it gets its own additive binary model (like number_motion /
motion_letters) rather than retraining sign_gru.onnx.

Classes (train_next.py maps any gloss != NEXT to OTHER):
  NEXT   ASL Citizen "NEXT" (15 train / 3 val / 13 test)
  OTHER  non-NEXT clips. Training negatives guarantee the Unit 1-2 signs (what the learner is actually
         signing right before NEXT), then fill with a random spread of other ASL Citizen signs.

   Columns: split, participant, video, gloss, source
   `video` is the catalog filename; extract_motion.py resolves it from source=aslcitizen.

   Usage (from ml/): .venv/bin/python make_next_manifest.py
"""
import csv
import random
from pathlib import Path

DATA = Path(__file__).parent / "data"
CATALOG = DATA / "catalog.csv"
UNIT12 = {line.strip() for line in open(DATA / "unit1-2.txt") if line.strip() and not line.startswith("#")}

NEXT = "NEXT"
OTHER_TRAIN = 220
OTHER_VAL = 30
OTHER_TEST = 40
PER_UNIT12_TRAIN = 2  # caps the unit 1-2 sign negatives, so they can't crowd out the random spread


def main():
    rows = list(csv.DictReader(open(CATALOG, newline="")))
    next_rows = [r for r in rows if r["gloss"] == NEXT]
    other = [r for r in rows if r["gloss"] != NEXT]

    rng = random.Random(0)

    def pick(pool, n):
        return rng.sample(pool, min(n, len(pool)))

    # Training negatives: guarantee the unit 1-2 signs (the false-positive risk), then a broad random fill.
    train_pool = [r for r in other if r["split"] == "train"]
    train_unit12 = [r for r in train_pool if r["gloss"] in UNIT12]
    train_rest = [r for r in train_pool if r["gloss"] not in UNIT12]
    train_other = []
    for g in sorted(UNIT12):
        train_other.extend(pick([r for r in train_unit12 if r["gloss"] == g], PER_UNIT12_TRAIN))
    train_other += pick(train_rest, OTHER_TRAIN - len(train_other))

    val_other = pick([r for r in other if r["split"] == "val"], OTHER_VAL)
    test_other = pick([r for r in other if r["split"] == "test"], OTHER_TEST)

    fieldnames = ["split", "participant", "video", "gloss", "source"]
    with open(DATA / "next.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in sorted(next_rows, key=lambda r: (r["split"], r["video"])):
            w.writerow(dict(split=r["split"], participant=r["participant"], video=r["video"], gloss=NEXT, source="aslcitizen"))
        for split, rows in (("train", train_other), ("val", val_other), ("test", test_other)):
            for r in sorted(rows, key=lambda r: r["video"]):
                w.writerow(dict(split=split, participant=r["participant"], video=r["video"], gloss=r["gloss"], source="aslcitizen"))

    from collections import Counter
    c = Counter(r["gloss"] for r in next_rows)
    o = Counter("NEXT" if r["gloss"] == NEXT else "OTHER" for r in next_rows + train_other + val_other + test_other)
    print(f"NEXT clips: {dict(c)}")
    print(f"manifest: {o['NEXT']} NEXT / {o['OTHER']} OTHER  "
          f"(train {OTHER_TRAIN - 0}, val {len(val_other)}, test {len(test_other)} negatives)")


if __name__ == "__main__":
    main()
