"""Extract per-frame landmarks for the movement-sign manifests -> /Volumes/Extreme SSD/asl-landmarks/<video>.npz

Same .npz layout as extract.py (hands/pose/face/blend), so dataset.py's load_clip reads them unchanged.
Handles videos from any source named in the manifest (aslcitizen, wlasl, signalpha).

Usage (from ml/): .venv/bin/python extract_motion.py [workers=6] [manifest=data/motion_numbers.csv]
"""
import csv, sys, time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from extract import extract

ROOTS = {
    "aslcitizen": Path("/Volumes/Extreme SSD/ASL_Citizen.zip/ASL_Citizen/videos"),
    "wlasl": Path("/Volumes/Extreme SSD/senior-design-asl/WLASL-letters-numbers/videos"),
    "signasl": Path("/Volumes/Extreme SSD/senior-design-asl/signasl-numbers"),
}
OUT = Path("/Volumes/Extreme SSD/asl-landmarks")


def resolve(row):
    if row["source"] == "signalpha":
        return Path(row["video"])  # absolute path stored in the manifest
    return ROOTS[row["source"]] / row["video"]


def work(row):
    out = OUT / (Path(row["video"]).stem + ".npz")
    if out.exists():
        return row["video"], None
    try:
        data = extract(resolve(row))
        np.savez(out.with_suffix(".tmp.npz"), **data)
        out.with_suffix(".tmp.npz").rename(out)
        return row["video"], len(data["hands"])
    except Exception as e:
        return row["video"], f"ERROR {e!r}"


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    manifest = sys.argv[2] if len(sys.argv) > 2 else "data/motion_numbers.csv"
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(manifest, newline="")))
    todo = [r for r in rows if not (OUT / (Path(r["video"]).stem + ".npz")).exists()]
    print(f"{len(rows)} clips, {len(rows) - len(todo)} done, {len(todo)} to do, {workers} workers", flush=True)
    t0, errors = time.time(), []
    with Pool(workers) as pool:
        for n, (video, res) in enumerate(pool.imap_unordered(work, todo), 1):
            if isinstance(res, str):
                errors.append((video, res))
            if n % 10 == 0 or n == len(todo):
                print(f"{n}/{len(todo)}  {time.time()-t0:.0f}s", flush=True)
    print(f"finished; {len(errors)} errors")
    for v, e in errors:
        print(v, e)
