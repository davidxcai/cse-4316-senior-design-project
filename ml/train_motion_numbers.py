"""Train the movement-numbers classifier (lesson 1.3 numbers 10-15) on the data we could find.

Classes:
  ELEVEN  ASL Citizen (30 clips, multi-signer, same license as the sign model) + signasl train clips
  TEN     WLASL-letters-numbers + signasl.org dictionary clips
  TWELVE/THIRTEEN/FOURTEEN/FIFTEEN  signasl.org dictionary clips (scraped; see make_motion_manifests.py)
  OTHER   ASL Citizen digits 0-9 (data/digits.csv, train split). Static handshapes, so the model
          learns "this is a static number, not a movement number" and can reject.

This model is additive: sign_gru.onnx and handshape.onnx are untouched.

Features: identical to the sign model (dataset.load_clip/trim/to_tensor, hands-only [T=64, 256]),
so the browser's preprocess.ts works unchanged. Model: SignGRU from train.py.

Usage (from ml/): .venv/bin/python train_motion_numbers.py [--epochs 120] [--export]
"""
import argparse, csv, json
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

from dataset import LANDMARK_DIR, augment, load_clip, to_tensor, trim
from train import SignGRU

MANIFEST = Path("data/motion_numbers.csv")
DIGITS = Path("data/digits.csv")
CKPT = Path("runs/motion_numbers/best.pt")
CLASSES = ["ELEVEN", "TEN", "TWELVE", "THIRTEEN", "FOURTEEN", "FIFTEEN", "OTHER"]
DIGIT_GLOSSES = {"ZERO", "ONE", "TWO", "THREE", "FOUR", "SIX", "SEVEN", "EIGHT", "NINE"}
GROUPS = ("hands",)


def load_rows():
    """[(x_tensor, class_index, split)] for every movement-number clip, plus OTHER from static digits."""
    rows = []
    for r in csv.DictReader(open(MANIFEST, newline="")):
        p = LANDMARK_DIR / (Path(r["video"]).stem + ".npz")
        if not p.exists():
            continue
        rows.append((r["gloss"], r["split"], p))
    # OTHER: static digit clips (train only), so a static number seen at test time is rejected
    for r in csv.DictReader(open(DIGITS, newline="")):
        if r["split"] != "train" or r["gloss"] not in DIGIT_GLOSSES:
            continue
        p = LANDMARK_DIR / (Path(r["video"]).stem + ".npz")
        if p.exists():
            rows.append(("OTHER", "train", p))
    return rows


class MotionNumbers(Dataset):
    def __init__(self, rows, split, train, seed=0):
        self.train, self.rng = train, np.random.default_rng(seed)
        self.x, self.y = [], []
        for gloss, s, p in rows:
            if s != split:
                continue
            clip = trim(load_clip(p, GROUPS))
            self.x.append(clip)
            self.y.append(CLASSES.index(gloss))

    def __len__(self):
        return len(self.x)

    def __getitem__(self, i):
        c = augment(self.x[i], self.rng) if self.train else self.x[i]
        return to_tensor(c, GROUPS), self.y[i]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=120)
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args()

    rows = load_rows()
    tr = MotionNumbers(rows, "train", train=True)
    va = MotionNumbers(rows, "val", train=False)
    te = MotionNumbers(rows, "test", train=False)
    from collections import Counter
    print(f"classes={CLASSES}  train={Counter(CLASSES[i] for i in tr.y)}  val={Counter(CLASSES[i] for i in va.y)}  "
          f"test={Counter(CLASSES[i] for i in te.y)}", flush=True)

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    torch.manual_seed(0)
    model = SignGRU(tr[0][0].shape[1], len(CLASSES)).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-2)
    tl = DataLoader(tr, batch_size=32, shuffle=True)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-3, total_steps=a.epochs * len(tl))

    best, best_ep = -1.0, 0
    for ep in range(1, a.epochs + 1):
        model.train()
        for x, y in tl:
            x, y = x.to(device), y.to(device)
            loss = torch.nn.functional.cross_entropy(model(x), y, label_smoothing=0.1)
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step()

        @torch.no_grad()
        def acc(ds):
            model.eval()
            xs = torch.stack([ds[i][0] for i in range(len(ds))]).to(device)
            ys = torch.tensor([ds[i][1] for i in range(len(ds))]).to(device)
            return (model(xs).argmax(1) == ys).float().mean().item()

        v = acc(va)
        if v > best:
            best, best_ep = v, ep
            CKPT.parent.mkdir(parents=True, exist_ok=True)
            torch.save(dict(model=model.state_dict(), in_dim=tr[0][0].shape[1], classes=CLASSES), CKPT)
        if ep % 20 == 0 or ep == a.epochs:
            print(f"ep {ep:>3}  val acc {v:.3f}  (test {acc(te):.3f})", flush=True)
    print(f"best val {best:.3f} at ep {best_ep}", flush=True)

    # held-out report
    ck = torch.load(CKPT, map_location=device)
    model.load_state_dict(ck["model"]); model.eval()

    @torch.no_grad()
    def report(ds, tag):
        xs = torch.stack([ds[i][0] for i in range(len(ds))]).to(device)
        ys = np.array([ds[i][1] for i in range(len(ds))])
        logits = model(xs).cpu().numpy()
        pred = logits.argmax(1)
        print(f"{tag}: {len(ys)} clips, top-1 {float((pred == ys).mean()):.3f}")
        for ci, c in enumerate(CLASSES):
            m = ys == ci
            if m.any():
                from collections import Counter
                print(f"  {c:<8} {m.sum():>2} clips -> {dict(Counter(CLASSES[p] for p in pred[m]))}")

    report(va, "val")
    report(te, "test")
    # rejection sanity: held-out static digits should NOT be accepted as ELEVEN/TEN
    @torch.no_grad()
    def reject_report():
        xs, ys = [], []
        for r in csv.DictReader(open(DIGITS, newline="")):
            if r["split"] not in ("val", "test") or r["gloss"] not in DIGIT_GLOSSES:
                continue
            p = LANDMARK_DIR / (Path(r["video"]).stem + ".npz")
            if p.exists():
                xs.append(to_tensor(trim(load_clip(p, GROUPS)), GROUPS)); ys.append(r["gloss"])
        if xs:
            logits = model(torch.stack(xs).to(device)).cpu().numpy()
            pred = logits.argmax(1)
            ok = np.isin(pred, [CLASSES.index("OTHER")]).mean()
            print(f"reject: {len(ys)} held-out static digits -> {ok:.3f} predicted OTHER (not ELEVEN/TEN)")

    reject_report()

    if a.export:
        out = Path("../public/model")
        out.mkdir(parents=True, exist_ok=True)
        dummy = torch.zeros(1, 64, tr[0][0].shape[1])
        torch.onnx.export(model.cpu(), dummy, str(out / "number_motion.onnx"), input_names=["x"], output_names=["logits"],
                          opset_version=17, dynamo=False)
        json.dump(CLASSES, open(out / "number_motion_labels.json", "w"))
        print("wrote", out / "number_motion.onnx")


if __name__ == "__main__":
    main()
