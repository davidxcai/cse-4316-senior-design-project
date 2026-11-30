"""Build the training manifests for the two new movement-sign models.

   data/motion_numbers.csv   movement numbers 10-15 that have video:
       ELEVEN  ASL Citizen "numbers" collection (multi-signer, same license as the rest)
       TEN     WLASL-letters-numbers (scraped dictionary clips)
   data/motion_letters.csv   moving letters J and Z (plus the other letters as negatives):
       SignAlphaSet ASL_dynamic <A-Z>/<clip>.avi  and  WLASL-letters-numbers <letter>__*.mp4

   Columns: split, participant, video, gloss, source
   `video` is the filename; the extractor resolves the path from `source`.

   Numbers 12-15 (TWELVE, THIRTEEN, FOURTEEN, FIFTEEN) have no source in any on-disk dataset, so
   they are intentionally absent; they stay "skip Produce" until a source is found.

   Usage (from ml/): .venv/bin/python make_motion_manifests.py
"""
import csv, json
from pathlib import Path

DATA = Path(__file__).parent
ROOT = Path("/Volumes/Extreme SSD/ASL_Citizen.zip/ASL_Citizen")
SDA = Path("/Volumes/Extreme SSD/senior-design-asl")
WLASL_JSON = SDA / "WLASL-letters-numbers/wlasl_letter_number_instances.json"
WLASL_VID = SDA / "WLASL-letters-numbers/videos"
SIGNASL = SDA / "signasl-numbers"


def elewen_clips():
    """ASL Citizen ELEVEN clips, straight from the catalog (which lists every clip with its split)."""
    for r in csv.DictReader(open(DATA / "data/catalog.csv", newline="")):
        if r["gloss"] == "ELEVEN":
            yield dict(split=r["split"], participant=r["participant"], video=r["video"], gloss="ELEVEN", source="aslcitizen")


def wlasl_clips(glosses):
    """WLASL clips for the given glosses that are actually on disk. `participant` = source+signer id."""
    meta = json.load(open(WLASL_JSON))
    on_disk = {p.name: p for p in WLASL_VID.glob("*.mp4")}
    rows = []
    for name, p in sorted(on_disk.items()):
        gloss, src, vid = name[:-4].split("__")
        if gloss not in glosses:
            continue
        info = meta.get(vid, {})
        split = info.get("split", "test")  # default test: never trained on, so it can't inflate train
        participant = f"{src}-{info.get('signer_id', '?')}"
        rows.append(dict(split=split, participant=participant, video=name, gloss=gloss.upper(), source="wlasl"))
    return rows


def signalpha_clips(letters):
    """SignAlphaSet ASL_dynamic clips: <letter>/<clip>.avi. No signer metadata, so signer = letter."""
    letters = set(letters)  # membership by exact single char; `"NO" in "A..Z"` is True as a substring
    out = []
    for d in sorted((SDA / "SignAlphaSet/extracted/ASL_dynamic").iterdir()):
        if not d.is_dir() or d.name.upper() not in letters:
            continue
        for v in sorted(d.glob("*.avi")):
            out.append(dict(split="test", participant=f"signalphaset-{d.name}", video=str(v), gloss=d.name.upper(), source="signalpha"))
    return out


# signasl.org dictionary clips for numbers 10-15 (scraped dictionary/CDN mp4s, no consent; same tier as WLASL).
# Test hold-out = the ASL Signbank clip (a studio native signer, independent of the scraped YouTube/dictionary pool).
# Val = one Texas-School-for-the-Deaf clip. ELEVEN keeps its clean ASL Citizen test set, so its signasl clips are
# train-only. `ten` has no ASL Signbank clip, so its ASL Search clip is the hold-out.
SIGNASL_TEST = {"ten": "ten__aslsearch_0", "eleven": "eleven__signbank_0", "twelve": "twelve__signbank_0",
                "thirteen": "thirteen__signbank_0", "fourteen": "fourteen__signbank_0", "fifteen": "fifteen__signbank_0"}
SIGNASL_VAL = {"ten": "ten__tsd_4", "eleven": "eleven__tsd_3", "twelve": "twelve__tsd_3",
               "thirteen": "thirteen__tsd_3", "fourteen": "fourteen__tsd_3", "fifteen": "fifteen__tsd_3"}


def signasl_clips():
    """signasl.org mp4s named <gloss>__<source>_<n>.mp4 in signasl-numbers/."""
    rows = []
    for p in sorted(SIGNASL.glob("*.mp4")):
        gloss = p.name.split("__")[0].upper()
        if gloss not in ("TEN", "ELEVEN", "TWELVE", "THIRTEEN", "FOURTEEN", "FIFTEEN"):
            continue
        key = gloss.lower()
        if key == "eleven":
            split = "train"  # keep ELEVEN's clean citizen val/test; signasl only adds train diversity
        elif p.stem == SIGNASL_TEST[key]:
            split = "test"
        elif p.stem == SIGNASL_VAL[key]:
            split = "val"
        else:
            split = "train"
        source = p.name.split("__")[1].split("_")[0]
        rows.append(dict(split=split, participant=f"signasl-{source}", video=p.name, gloss=gloss, source="signasl"))
    return rows


def write(name, rows):
    rows = sorted(rows, key=lambda r: (r["gloss"], r["split"], r["video"]))
    with open(DATA / "data" / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["split", "participant", "video", "gloss", "source"])
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    c = Counter(r["gloss"] for r in rows)
    print(f"{name}: {len(rows)} clips  " + "  ".join(f"{g}={n}" for g, n in sorted(c.items())))


if __name__ == "__main__":
    write("motion_numbers.csv", list(elewen_clips()) + wlasl_clips({"ten"}) + signasl_clips())
    write("motion_letters.csv", signalpha_clips("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + wlasl_clips("abcdefghijklmnopqrstuvwxyz"))
