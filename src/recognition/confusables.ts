/**
 * Letters the handshape model cannot reliably separate via landmarks, graded as one family.
 * Symmetric: each member maps to the whole group. Derived from ml/handshape/train_hs.py --cv
 * (2026-11-29): the only bidirectional letter confusions were R<->U (49/47) and M<->N (19/25).
 * S, T, E, A stayed out (all 1.00, zero off-diagonal); W<->6 and I<->J are digit/motion, not here.
 *
 * Kept (2026-11-29): a fist-letter image-crop CNN (ml/handshape/train_img.py) was tried as a replacement but
 * lost to the landmark model on held-out signers (0.790 vs 0.931 overall; M 0.528 vs 0.836, N 0.628 vs 0.756),
 * so landmarks remain the best separator and these families stay. Note M->E (22) and N->T (25) are one-way
 * confusions NOT folded here, so a correct M read as E is still graded wrong — a model-accuracy limit.
 */
export const LETTER_CONFUSABLES: Readonly<Record<string, readonly string[]>> = {
  M: ["M", "N"],
  N: ["M", "N"],
  R: ["R", "U"],
  U: ["R", "U"],
};

/** Label indices a letter may be graded as (itself + its confusables, deduped, sorted). */
export function confusableIndices(char: string, labels: readonly string[]): number[] {
  const group = LETTER_CONFUSABLES[char.toUpperCase()];
  const want = group ?? [char.toUpperCase()];
  return [...new Set(want.map((c) => labels.indexOf(c)).filter((i) => i >= 0))].sort((a, b) => a - b);
}
