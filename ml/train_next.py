"""Train the "NEXT" command-sign detector (UI control: sign NEXT to continue a lesson).

A binary SignGRU on the sign model's [T=64, 256] input:
  NEXT   ASL Citizen "NEXT" (15 train / 3 val / 13 test, multi-signer, clean license)
  OTHER  a spread of non-NEXT signs (unit 1-2 signs guaranteed), so the model learns "not NEXT"

Additive: sign_gru.onnx / handshape.onnx / number_motion.onnx / motion_letters.onnx are untouched.

Decision: NEXT is the only allowed class, so decideSign's minShare is moot; the OTHER probability is the
out-of-set mass. The report prints the P(NEXT) margin so the browser threshold (NEXT_DECISION_DEFAULTS in
src/recognition/decide.ts) can be set from real numbers.

Usage (from ml/): .venv/bin/python train_next.py [--epochs 150] [--export]
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

from dataset import LANDMARK_DIR, augment, load_clip, to_tensor, trim
from train import SignGRU

MANIFEST = Path("data/next.csv")
CKPT = Path("runs/next/best.pt")
CLASSES = ["NEXT", "OTHER"]
GROUPS = ("hands",)


def load_rows():
    """[(x_tensor_source_path, class_index, split, gloss)] for every manifest clip with extracted landmarks."""
    rows = []
    for r in csv.DictReader(open(MANIFEST, newline="")):
        p = LANDMARK_DIR / (Path(r["video"]).stem + ".npz")
        if not p.exists():
            continue
        y = 0 if r["gloss"] == "NEXT" else 1
        rows.append((p, y, r["split"], r["gloss"]))
    return rows


class NextDataset(Dataset):
    def __init__(self, rows, split, train, seed=0):
        self.train, self.rng = train, np.random.default_rng(seed)
        self.x, self.y, self.gloss = [], [], []
        for p, y, s, g in rows:
            if s != split:
                continue
            self.x.append(trim(load_clip(p, GROUPS)))
            self.y.append(y)
            self.gloss.append(g)

    def __len__(self):
        return len(self.x)

    def __getitem__(self, i):
        c = augment(self.x[i], self.rng) if self.train else self.x[i]
        return to_tensor(c, GROUPS), self.y[i]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=150)
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args()

    rows = load_rows()
    tr = NextDataset(rows, "train", train=True)
    va = NextDataset(rows, "val", train=False)
    te = NextDataset(rows, "test", train=False)
    print(f"classes={CLASSES}  train={Counter(CLASSES[i] for i in tr.y)}  "
          f"val={Counter(CLASSES[i] for i in va.y)}  test={Counter(CLASSES[i] for i in te.y)}", flush=True)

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
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()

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
        if ep % 25 == 0 or ep == a.epochs:
            print(f"ep {ep:>3}  val acc {v:.3f}  (train {acc(tr):.3f}, test {acc(te):.3f})", flush=True)
    print(f"best val {best:.3f} at ep {best_ep}", flush=True)

    ck = torch.load(CKPT, map_location=device)
    model.load_state_dict(ck["model"])
    model.eval()

    @torch.no_grad()
    def report(ds, tag):
        xs = torch.stack([ds[i][0] for i in range(len(ds))]).to(device)
        ys = np.array([ds[i][1] for i in range(len(ds))])
        logits = model(xs).cpu().numpy()
        pred = logits.argmax(1)
        # P(NEXT) = softmax of the NEXT logit, used to pick the browser threshold
        z = logits - logits.max(1, keepdims=True)
        p = np.exp(z)
        p = p / p.sum(1, keepdims=True)
        p_next = p[:, 0]
        print(f"{tag}: {len(ys)} clips, top-1 {float((pred == ys).mean()):.3f}")
        for ci, cname in enumerate(CLASSES):
            m = ys == ci
            if m.any():
                print(f"  {cname:<6} {int(m.sum()):>3} clips -> {dict(Counter(CLASSES[p] for p in pred[m]))}")
        # the NEXT acceptance / OTHER rejection curve at a few thresholds
        if tag != "train":
            for t in (0.3, 0.4, 0.5, 0.6, 0.7):
                nxt = ys == 0
                accept = float((p_next[nxt] >= t).mean()) if nxt.any() else float("nan")
                fa = float((p_next[~nxt] >= t).mean()) if (~nxt).any() else float("nan")
                print(f"    P(NEXT)>={t}: NEXT accepted {accept:.2f}  OTHER false-accept {fa:.3f}")

    report(va, "val")
    report(te, "test")

    if a.export:
        out = Path("../public/model")
        out.mkdir(parents=True, exist_ok=True)
        dummy = torch.zeros(1, 64, tr[0][0].shape[1])
        torch.onnx.export(model.cpu(), dummy, str(out / "next.onnx"), input_names=["x"], output_names=["logits"],
                          opset_version=17, dynamo=False)
        json.dump(CLASSES, open(out / "next_labels.json", "w"))
        print("wrote", out / "next.onnx")


if __name__ == "__main__":
    main()
