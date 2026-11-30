"""Extract chirality- and orientation-normalized 96x96 hand crops from ASL-HG stills (letters A-Z).

Sibling of extract_hg.py; reuses its conventions (MediaPipe hand_landmarker.task, Pool workers,
P<n>_<LETTER>_<frame>.jpg naming, keep the larger hand when two are found, handedness == "Left").

Output: /Volumes/Extreme SSD/senior-design-asl/handshape/asl_hg_crops.npz with
  img    [N, 96, 96, 3] uint8  cropped, chirality- and orientation-normalized hand (RGB)
  label  [N]           "A".."Z"
  signer [N]           "P1".."P10"
  frame  [N]           global burst index from the filename (1..1000, matching asl_hg.npz)

Frames with no detected hand are dropped (counts printed per label). When two hands are found,
the larger one (by bbox area) is kept.

Chirality: MediaPipe labels the hand "Left"/"Right"; a "Left" hand is mirrored (image flipped
horizontally AND landmark x -> W - x) so every crop is canonical. Orientation: the hand is rotated
about the wrist so the middle-finger MCP (landmark 9) points straight up, then a padded square is
resampled to 96x96 with deterministic numpy bilinear (exact math mirrored later in TypeScript).

Usage (from ml/): .venv/bin/python handshape/extract_crops.py [workers=8]
"""
import math, re, sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from mediapipe import Image, ImageFormat
from mediapipe.tasks.python import BaseOptions, vision

SRC = Path("/Volumes/Extreme SSD/senior-design-asl/ASL-HG/extracted_raw/asl_dataset")
OUT = Path("/Volumes/Extreme SSD/senior-design-asl/handshape/asl_hg_crops.npz")
MODEL = str(Path("models/hand_landmarker.task").resolve())
PREVIEW = Path("handshape/crops_preview")

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
SIDE = 96  # output crop size
_hand = None


def crop_hand(img, px, py):
    """Deterministic crop of the hand described by landmark pixels (px, py) in an RGB image.

    img: [H, W, 3] uint8 RGB, already chirality-mirrored.
    px, py: float64 [21] landmark pixel coordinates (in img's coordinate system).
    Returns [96, 96, 3] uint8 RGB, or None if the wrist->MCP9 distance is degenerate.
    """
    H, W = img.shape[:2]
    wx, wy = float(px[0]), float(py[0])
    mx, my = float(px[9]), float(py[9])
    ux, uy = mx - wx, my - wy
    d = math.hypot(ux, uy)
    if d < 1e-6:
        return None

    # Rotation sending wrist->MCP9 (u) to (0, -d): finger points straight up in q-space.
    R = np.array([[-uy / d, ux / d], [-ux / d, -uy / d]], np.float64)
    Rt = R.T  # [[-uy/d, -ux/d], [ux/d, -uy/d]] (rotation inverse == transpose)

    p = np.stack([px - wx, py - wy], axis=0)  # [2, 21]
    q = R @ p                                 # [2, 21]
    qx, qy = q[0], q[1]
    bw = qx.max() - qx.min()
    bh = qy.max() - qy.min()
    m = max(bw, bh)
    pad = 0.25 * m
    side = m + 2.0 * pad
    ccx = 0.5 * (qx.min() + qx.max())
    ccy = 0.5 * (qy.min() + qy.max())

    oy, ox = np.indices((SIDE, SIDE))          # [SIDE, SIDE] each
    nx = (ox + 0.5) / SIDE - 0.5
    ny = (oy + 0.5) / SIDE - 0.5
    qqx = ccx + nx * side
    qqy = ccy + ny * side
    sx = wx + Rt[0, 0] * qqx + Rt[0, 1] * qqy
    sy = wy + Rt[1, 0] * qqx + Rt[1, 1] * qqy

    # Clamp so sampling never leaves the image (no border padding).
    sx = np.clip(sx, 0.0, W - 1.0)
    sy = np.clip(sy, 0.0, H - 1.0)

    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    x1 = np.minimum(x0 + 1, W - 1)
    y1 = np.minimum(y0 + 1, H - 1)
    fx = (sx - x0)[..., None]
    fy = (sy - y0)[..., None]

    imgf = img.astype(np.float32)
    c00 = imgf[y0, x0]
    c10 = imgf[y0, x1]
    c01 = imgf[y1, x0]
    c11 = imgf[y1, x1]
    top = c00 * (1.0 - fx) + c10 * fx
    bot = c01 * (1.0 - fx) + c11 * fx
    out = top * (1.0 - fy) + bot * fy
    return np.clip(out, 0.0, 255.0).astype(np.uint8)


def work(path):
    global _hand
    if _hand is None:
        _hand = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=MODEL), running_mode=vision.RunningMode.IMAGE, num_hands=2))
    bgr = cv2.imread(str(path))
    if bgr is None:
        return path, None, "nohand"
    h, w = bgr.shape[:2]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    r = _hand.detect(Image(ImageFormat.SRGB, rgb))
    if not r.hand_landmarks:
        return path, None, "nohand"

    def size(lms):
        xs = [p.x * w for p in lms]
        ys = [p.y * h for p in lms]
        return (max(xs) - min(xs)) * (max(ys) - min(ys))

    k = max(range(len(r.hand_landmarks)), key=lambda i: size(r.hand_landmarks[i]))
    left = r.handedness[k][0].category_name == "Left"
    lms = r.hand_landmarks[k]

    px = np.array([p.x * w for p in lms], np.float64)
    py = np.array([p.y * h for p in lms], np.float64)
    if left:                      # canonicalize chirality: mirror image + landmark x
        px = w - px
        img = rgb[:, ::-1, :]
    else:
        img = rgb

    crop = crop_hand(img, px, py)
    if crop is None:
        return path, None, "degenerate"
    return path, crop, None


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    jobs = sorted(p for d in SRC.iterdir() if d.is_dir() and d.name in LETTERS
                  for p in d.glob("*.jpg"))
    print(f"{len(jobs)} images ({len(LETTERS)} letters x 10 signers x 100 frames)", flush=True)

    rows = []          # (signer_index, label, frame, crop)
    miss, deg = {}, {}  # dropped (no hand / degenerate) counts per label
    with Pool(workers) as pool:
        for n, (p, res, reason) in enumerate(pool.imap_unordered(work, jobs, chunksize=32), 1):
            m = re.match(r"(P\d+)_([A-Z0-9])_(\d+)\.jpg", p.name)
            if reason == "nohand":
                miss[m.group(2)] = miss.get(m.group(2), 0) + 1
            elif reason == "degenerate":
                deg[m.group(2)] = deg.get(m.group(2), 0) + 1
            else:
                rows.append((int(m.group(1)[1:]), m.group(2), int(m.group(3)), res))
            if n % 2000 == 0:
                print(f"{n}/{len(jobs)}", flush=True)

    rows.sort(key=lambda r: (r[0], r[1], r[2]))

    # Save previews (a few letters x signers) before building the arrays.
    PREVIEW.mkdir(parents=True, exist_ok=True)
    picks = {("A", 1, 50), ("B", 2, 150), ("C", 3, 250), ("D", 4, 350), ("E", 5, 450),
             ("F", 6, 550), ("G", 7, 650), ("H", 8, 750), ("I", 9, 850), ("J", 10, 950),
             ("L", 1, 50), ("Y", 2, 150), ("Z", 3, 250)}
    by_key = {(r[1], r[0], r[2]): r[3] for r in rows}
    saved = 0
    for label, sidx, frame in sorted(picks):
        crop = by_key.get((label, sidx, frame))
        if crop is not None:
            cv2.imwrite(str(PREVIEW / f"{label}_P{sidx}_{frame}.jpg"), cv2.cvtColor(crop, cv2.COLOR_RGB2BGR))
            saved += 1
    print(f"previews saved: {saved}/{len(picks)} -> {PREVIEW.resolve()}", flush=True)

    img = np.stack([r[3] for r in rows])
    label = np.array([r[1] for r in rows])
    signer = np.array([f"P{r[0]}" for r in rows])
    frame = np.array([r[2] for r in rows], np.int64)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT, img=img, label=label, signer=signer, frame=frame)

    print(f"\nkept {len(rows)}; no hand: {sum(miss.values())} {dict(sorted(miss.items()))}"
          f"; degenerate: {sum(deg.values())} {dict(sorted(deg.items()))}")
    print(f"img dtype={img.dtype} shape={img.shape} min={img.min()} max={img.max()} mean={img.mean():.3f}")
    print(f"labels present: {sorted(set(label.tolist()))}")
    print(f"signers present: {sorted(set(signer.tolist()), key=lambda s: int(s[1:]))}")

    print("\nlabel x signer counts:")
    names = sorted(set(signer.tolist()), key=lambda s: int(s[1:]))
    counts = {(l, s): 0 for l in LETTERS for s in names}
    for l, s in zip(label, signer):
        counts[(l, s)] += 1
    print("    " + "  ".join(f"{s}" for s in names))
    for l in LETTERS:
        row = "  ".join(f"{counts[(l, s)]:>4}" for s in names)
        print(f"{l}  {row}")
    print("wrote", OUT)
