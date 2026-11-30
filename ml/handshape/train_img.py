"""Train the CNN hand-crop model on the fist letters {A, E, M, N, S, T} and prove (held-out signers)
that it beats the landmark model before building anything further.

Data: /Volumes/Extreme SSD/senior-design-asl/handshape/asl_hg_crops.npz (26 letters x 10 signers).
  img    [N, 96, 96, 3] uint8, chirality- and orientation-normalized (upright, right-handed).
  label  [N] "A".."Z";  signer [N] "P1".."P10";  frame [N] global burst index 1..1000.

Protocol (mirrors train_hs.py): leave-2-signers-out, 5 folds over P1..P10, split strictly by signer
(never randomly across frames -- a random 80/20 split is leakage). Augment train only, no horizontal flip
(chirality is already canonical). Baseline is train_hs.py --cv's per-class accuracy for the same 6 letters.

Usage (from ml/): .venv/bin/python handshape/train_img.py [--epochs N] [--no-save]
  Always: 5-fold CV, per-fold held-out accuracy + confusion matrix, side-by-side vs the landmark model.
  If the image model beats the landmark model on held-out signers, trains on all 10 signers and saves
  runs/handshape_img/best.pt = {model, labels, S, ch}.

Result (2026-11-29): the image model does NOT beat the landmark model, so no checkpoint was saved and the
  confusables stay (see src/recognition/confusables.ts). Held-out per-letter (image vs landmark): M 0.528 vs
  0.836, N 0.628 vs 0.756, A 0.800 vs 1.000, S 0.820 vs 0.996, T 0.964 vs 1.000, E 1.000 vs 1.000; overall
  0.790 vs 0.931. The whole-hand crop flattens the tucked thumb, which is the one signal separating the fist
  letters; landmarks carry it better. Do not re-run expecting a different outcome unless the crop or features
  change (e.g. a tight thumb-region crop instead of the full 96x96 hand).
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn

from img_net import HandCnn

DATA = Path("/Volumes/Extreme SSD/senior-design-asl/handshape/asl_hg_crops.npz")
OUT = Path("runs/handshape_img/best.pt")  # nested -> covered by ml/.gitignore runs/*/*.pt
LABELS = ["A", "E", "M", "N", "S", "T"]   # class index == this exact order (export depends on it)
S = 96
CH = (24, 48, 96, 128)
SUBSAMPLE = 4
EPOCHS = 60
BATCH = 128
PATIENCE = 12

# Landmark model baseline (train_hs.py --cv, 35-class model, leave-2-signers-out, same 1500 samples).
# {letter: (correct, total)} recorded from the actual run; kept here for the side-by-side table.
BASELINE = {"A": (250, 250), "E": (250, 250), "M": (209, 250), "N": (189, 250), "S": (249, 250), "T": (250, 250)}


def load():
    z = np.load(DATA)
    keep = np.isin(z["label"], LABELS) & (z["frame"] % SUBSAMPLE == 0)
    img = z["img"][keep].astype(np.uint8)
    y = np.array([LABELS.index(l) for l in z["label"][keep]])
    return img, y, z["signer"][keep]


def to_nchw(imgs):
    """uint8 [B,96,96,3] HWC RGB -> float32 [B,3,96,96] in [0,1]."""
    return imgs.astype(np.float32).transpose(0, 3, 1, 2) / 255.0


def geom_aug(img, rng):
    """In-plane rotation +-15 deg, scale +-10%, translation +-5% (no horizontal flip). img uint8 HWC."""
    h, w = img.shape[:2]
    angle = rng.uniform(-15, 15)
    scale = rng.uniform(0.9, 1.1)
    tx = rng.uniform(-0.05, 0.05) * w
    ty = rng.uniform(-0.05, 0.05) * h
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
    M[0, 2] += tx
    M[1, 2] += ty
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def color_aug(x, rng):
    """Brightness / contrast / per-channel color jitter +-20%. x float32 NCHW [B,3,96,96] in [0,1]."""
    B = len(x)
    x = x.astype(np.float32, copy=False)
    c = rng.uniform(0.8, 1.2, (B, 1, 1, 1)).astype(np.float32)   # contrast
    b = rng.uniform(0.8, 1.2, (B, 1, 1, 1)).astype(np.float32)   # brightness
    col = rng.uniform(0.8, 1.2, (B, 3, 1, 1)).astype(np.float32)  # color
    x = (x - 0.5) * c + 0.5
    x = x * b * col
    return np.clip(x, 0.0, 1.0).astype(np.float32)


def bg_aug(x, rng):
    """Replace the (light, controlled) background with a random color. Optional; keeps the model from
    keying on ASL-HG's studio background. Background estimated from the border pixels. x NCHW [0,1]."""
    x = x.astype(np.float32, copy=False)
    B = len(x)
    border = np.concatenate([x[:, :, :8, :].reshape(B, 3, -1), x[:, :, -8:, :].reshape(B, 3, -1),
                             x[:, :, :, :8].reshape(B, 3, -1), x[:, :, :, -8:].reshape(B, 3, -1)], axis=2)
    bg = np.median(border, axis=2)                                  # [B,3]
    hand = np.sqrt(((x - bg[:, :, None, None]) ** 2).sum(1)) > 0.15  # [B,96,96]
    if not hand.any():
        return x
    color = rng.uniform(0.0, 1.0, (B, 3)).astype(np.float32)[:, :, None, None]
    return np.where(hand[:, None, :, :], x, color).astype(np.float32)


def make_batch(imgs, rng):
    """uint8 [B,96,96,3] -> augmented float32 [B,3,96,96]."""
    out = np.empty((len(imgs), 3, S, S), np.float32)
    for i in range(len(imgs)):
        out[i] = geom_aug(imgs[i], rng).transpose(2, 0, 1)
    out *= 1.0 / 255.0
    out = color_aug(out, rng)
    out = bg_aug(out, rng)
    return out


def train(X, y, seed=0, epochs=EPOCHS, val=None):
    """val = (Xv float NCHW, yv) or None; if given, early-stop on it and restore best weights."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    device = torch.device("mps") if torch.backends.mps.is_available() else torch.device("cpu")
    m = HandCnn(len(LABELS), CH).to(device)
    opt = torch.optim.AdamW(m.parameters(), lr=2e-3, weight_decay=1e-2)
    n_batch = int(np.ceil(len(X) / BATCH))
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=2e-3, total_steps=epochs * n_batch)
    if val is not None:
        Xv = torch.from_numpy(val[0]).to(device)   # move the val set once
        yv = val[1]
    else:
        Xv = yv = None
    best_acc, best_state, stall = -1.0, None, 0
    for _ in range(epochs):
        m.train()
        # Augment the whole epoch on CPU, then a single (not per-batch) copy to the device.
        # Per-batch .to() on MPS does a blocking copy_and_sync that serializes with the GPU.
        perm = rng.permutation(len(X))
        Xt = torch.from_numpy(make_batch(X[perm], rng)).to(device)
        yt = torch.from_numpy(y[perm]).to(device)
        for i in range(0, len(X), BATCH):
            loss = nn.functional.cross_entropy(m(Xt[i:i + BATCH]), yt[i:i + BATCH], label_smoothing=0.1)
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        if val is not None:
            m.eval()
            with torch.no_grad():
                acc = (m(Xv).argmax(1).cpu().numpy() == yv).mean()
            if acc > best_acc:
                best_acc, best_state, stall = acc, {k: v.detach().cpu().clone() for k, v in m.state_dict().items()}, 0
            else:
                stall += 1
                if stall >= PATIENCE:
                    break
    if best_state is not None:
        m.load_state_dict(best_state)
    return m.eval(), device


@torch.no_grad()
def probs(m, X):
    device = next(m.parameters()).device
    m.eval()
    Xt = torch.from_numpy(X).to(device)
    out = []
    for i in range(0, len(X), BATCH):
        out.append(torch.softmax(m(Xt[i:i + BATCH]), 1).cpu().numpy())
    return np.concatenate(out)


def confusion(yp, yt):
    """6x6 true->pred counts over LABELS."""
    C = np.zeros((len(LABELS), len(LABELS)), int)
    for t, p in zip(yt, yp):
        C[t, p] += 1
    return C


def show_cm(C):
    print("      " + " ".join(f"{c:>5}" for c in LABELS))
    for i, c in enumerate(LABELS):
        print(f"  {c}  " + " ".join(f"{n:>5}" for n in C[i]))


def cv(img, y, signers):
    names = sorted(set(signers), key=lambda s: int(s[1:]))
    correct = np.zeros(len(LABELS)); total = np.zeros(len(LABELS))
    fold_acc = []
    C = np.zeros((len(LABELS), len(LABELS)), int)
    for k in range(0, len(names), 2):
        test = np.isin(signers, names[k:k + 2])
        Xtr, ytr = img[~test], y[~test]
        Xv, yv = to_nchw(img[test]), y[test]
        m, _ = train(Xtr, ytr, seed=k // 2, val=(Xv, yv))
        pred = probs(m, Xv).argmax(1)
        acc = (pred == yv).mean()
        fold_acc.append(acc)
        for t, p in zip(yv, pred):
            total[t] += 1; correct[t] += t == p
        C += confusion(pred, yv)
        print(f"fold test={names[k:k+2]}  held-out acc {acc:.3f}", flush=True)
    return correct, total, fold_acc, C


if __name__ == "__main__":
    epochs = EPOCHS
    if "--epochs" in sys.argv:
        epochs = int(sys.argv[sys.argv.index("--epochs") + 1])
    img, y, signers = load()
    print(f"{len(img)} fist-letter crops, {len(LABELS)} classes, {len(set(signers))} signers "
          f"(subsample frame%{SUBSAMPLE}==0)", flush=True)
    print(f"HandCnn params: {sum(p.numel() for p in HandCnn(len(LABELS), CH).parameters()):,}\n", flush=True)

    correct, total, fold_acc, C = cv(img, y, signers)

    img_acc = {c: correct[i] / total[i] for i, c in enumerate(LABELS)}
    img_overall = correct.sum() / total.sum()
    base_acc = {c: a / b for c, (a, b) in BASELINE.items()}
    base_overall = sum(a for a, _ in BASELINE.values()) / sum(b for _, b in BASELINE.values())

    print("\n=== held-out per-letter accuracy (leave-2-signers-out) ===")
    print(f"{'letter':<8}{'image':>8}{'landmark':>10}")
    for c in LABELS:
        print(f"{c:<8}{img_acc[c]:>8.3f}{base_acc[c]:>10.3f}")
    print(f"{'overall':<8}{img_overall:>8.3f}{base_overall:>10.3f}")
    print(f"\nfold accuracies: " + " ".join(f"{a:.3f}" for a in fold_acc) + f"  (mean {np.mean(fold_acc):.3f})")

    print("\n=== image-model confusion matrix (true->pred) ===")
    show_cm(C)
    # top off-diagonal confusions
    off = [(LABELS[i], LABELS[j], C[i, j]) for i in range(len(LABELS)) for j in range(len(LABELS)) if i != j and C[i, j]]
    print("top confusions:", ", ".join(f"{a}->{b}:{n}" for a, b, n in sorted(off, key=lambda kv: -kv[2])[:12]))

    # "Clearly beats": strictly better overall, better on the hard letters M and N (where the landmark
    # model actually fails), and no meaningful regression on the near-perfect easy letters.
    hard_win = img_acc["M"] > base_acc["M"] + 1e-9 and img_acc["N"] > base_acc["N"] + 1e-9
    easy_ok = all(img_acc[c] >= base_acc[c] - 0.02 for c in "AEST")
    beat = img_overall > base_overall + 1e-9 and hard_win and easy_ok
    print(f"\nDECISION: image {'BEATS' if beat else 'does NOT clearly beat'} landmark on held-out signers "
          f"({img_overall:.3f} vs {base_overall:.3f} overall)")

    if beat and "--no-save" not in sys.argv:
        # Train the deployable checkpoint on all 10 signers (mirrors train_hs --export).
        m, _ = train(img, y, seed=0, epochs=epochs, val=None)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"model": m.state_dict(), "labels": LABELS, "S": S, "ch": CH}, OUT)
        print(f"saved {OUT} (labels={LABELS}, S={S}, ch={CH}); fold-averaged held-out acc {np.mean(fold_acc):.3f}")
    elif beat:
        print("--no-save set: not writing checkpoint")
