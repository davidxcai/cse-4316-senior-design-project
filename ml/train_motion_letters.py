"""Train the J/Z motion classifier (lesson 1.2) to replace the rule-based motion check.

Data: ml/extract_motion_eval.py already extracted SignAlphaSet + WLASL letter videos into
/Volumes/Extreme SSD/senior-design-asl/motion-eval/landmarks.json (browser Frame format). Those clips
have shoulders, so we reuse the exact sign-model pipeline (dataset.load_clip -> trim -> augment ->
to_tensor -> [64,256]).

Classes:
  J       SignAlphaSet (10) + WLASL (2)
  Z       SignAlphaSet (10); WLASL has no z
  OTHER   every other letter (A-I, K-Y), so the model learns "not a moving letter" and can reject.

Caveat: SignAlphaSet letters come from 1-2 signers, so held-out-clip numbers are optimistic (same
caveat as the handshape model's "92% on stills"). There is no multi-signer moving-letter dataset with
clean licensing; these are the scraped sets the project now trains on.

Usage (from ml/): .venv/bin/python train_motion_letters.py [--epochs 150] [--export]
"""
import argparse, json
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

from dataset import LANDMARK_DIR, augment, load_clip, to_tensor, trim
from train import SignGRU

LANDMARKS = Path("/Volumes/Extreme SSD/senior-design-asl/motion-eval/landmarks.json")
CKPT = Path("runs/motion_letters/best.pt")
CLASSES = ["J", "Z", "OTHER"]
GROUPS = ("hands",)


def save_clip_npz(c):
    """Write one JSON clip to LANDMARK_DIR as the extract.py .npz layout, so load_clip() reads it unchanged."""
    safe = "motionletter_" + c["source"] + "_" + c["id"].replace("/", "_").replace(" ", "_")
    p = LANDMARK_DIR / (safe + ".npz")
    if p.exists():
        return p
    T = len(c["frames"])
    hands = np.full((T, 2, 21, 3), np.nan, np.float32)
    pose = np.full((T, 33, 4), np.nan, np.float32)
    face = np.full((T, 478, 3), np.nan, np.float32)
    blend = np.full((T, 52), np.nan, np.float32)
    for i, f in enumerate(c["frames"]):
        for s in (0, 1):
            if f["hands"][s] is not None:
                hands[i, s] = np.asarray(f["hands"][s], np.float32).reshape(21, 3)
        if f["shoulders"]:
            pose[i, 11, :3], pose[i, 11, 3] = f["shoulders"][0], 1.0
            pose[i, 12, :3], pose[i, 12, 3] = f["shoulders"][1], 1.0
    np.savez(p, hands=hands, pose=pose, face=face, blend=blend)
    return p


def load_clips():
    """[(load_clip output dict, class index)] — the exact same normalization path as the sign model."""
    clips = json.load(open(LANDMARKS))["clips"]
    out = []
    for c in clips:
        p = save_clip_npz(c)
        clip = load_clip(p, GROUPS)  # body-normalized, pose/face/blend dropped (GROUPS = hands)
        if not clip["present"].any():
            continue
        y = CLASSES.index(c["label"] if c["label"] in ("J", "Z") else "OTHER")
        out.append((trim(clip), y))
    return out


class LetterDataset(Dataset):
    def __init__(self, clips, idx, train, seed=0):
        self.clips, self.idx = clips, idx
        self.train = train
        self.rng = np.random.default_rng(seed)

    def __len__(self):
        return len(self.idx)

    def __getitem__(self, i):
        c, y = self.clips[self.idx[i]]
        c = augment(c, self.rng) if self.train else c
        return to_tensor(c, GROUPS), y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=150)
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args()

    clips = load_clips()
    ys = np.array([y for _, y in clips])
    print(f"{len(clips)} clips: J={int((ys == 0).sum())} Z={int((ys == 1).sum())} OTHER={int((ys == 2).sum())}")

    rng = np.random.default_rng(0)
    tr_idx, va_idx = [], []
    for c in np.unique(ys):
        idx = rng.permutation(np.where(ys == c)[0])
        k = max(1, int(0.25 * len(idx)))
        va_idx.extend(idx[:k]); tr_idx.extend(idx[k:])
    tr_idx, va_idx = np.array(tr_idx), np.array(va_idx)

    dim = to_tensor(clips[0][0], GROUPS).shape[1]
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    torch.manual_seed(0)
    model = SignGRU(dim, len(CLASSES)).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-2)
    tl = DataLoader(LetterDataset(clips, tr_idx, train=True), batch_size=32, shuffle=True)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-3, total_steps=a.epochs * len(tl))

    best, best_ep = -1.0, 0
    for ep in range(1, a.epochs + 1):
        model.train()
        for xb, yb in tl:
            xb, yb = xb.to(device), yb.to(device)
            loss = torch.nn.functional.cross_entropy(model(xb), yb, label_smoothing=0.1)
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step()

        @torch.no_grad()
        def acc(idx):
            model.eval()
            xb = torch.stack([to_tensor(clips[i][0], GROUPS) for i in idx]).to(device)
            yb = torch.tensor(ys[idx]).to(device)
            return (model(xb).argmax(1) == yb).float().mean().item()

        v = acc(va_idx)
        if v > best:
            best, best_ep = v, ep
            CKPT.parent.mkdir(parents=True, exist_ok=True)
            torch.save(dict(model=model.state_dict(), in_dim=dim, classes=CLASSES), CKPT)
        if ep % 25 == 0 or ep == a.epochs:
            print(f"ep {ep:>3}  val acc {v:.3f}  (train {acc(tr_idx):.3f})", flush=True)
    print(f"best val {best:.3f} at ep {best_ep}", flush=True)

    ck = torch.load(CKPT, map_location=device)
    model.load_state_dict(ck["model"]); model.eval()

    @torch.no_grad()
    def report(idx, tag):
        xb = torch.stack([to_tensor(clips[i][0], GROUPS) for i in idx]).to(device)
        yb = ys[idx]
        pred = model(xb).argmax(1).cpu().numpy()
        print(f"{tag}: {len(idx)} clips, top-1 {float((pred == yb).mean()):.3f}")
        for ci, c in enumerate(CLASSES):
            m = yb == ci
            if m.any():
                from collections import Counter
                print(f"  {c:<6} {int(m.sum()):>3} clips -> {dict(Counter(CLASSES[p] for p in pred[m]))}")

    report(va_idx, "val")
    report(tr_idx, "train")

    if a.export:
        out = Path("../public/model")
        out.mkdir(parents=True, exist_ok=True)
        dummy = torch.zeros(1, 64, dim)
        torch.onnx.export(model.cpu(), dummy, str(out / "motion_letters.onnx"), input_names=["x"], output_names=["logits"],
                          opset_version=17, dynamo=False)
        json.dump(CLASSES, open(out / "motion_letters_labels.json", "w"))
        print("wrote", out / "motion_letters.onnx")


if __name__ == "__main__":
    main()
