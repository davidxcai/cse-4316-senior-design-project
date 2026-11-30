/**
 * Handshapes the handshape model cannot reliably separate via landmarks, graded as one family (symmetric: each
 * member maps to the whole group). Letter pairs from ml/handshape/train_hs.py --cv (2026-11-29): the only
 * bidirectional letter confusions were R<->U (49/47) and M<->N (19/25). S, T, E, A stayed out (all 1.00, zero
 * off-diagonal); I<->J is motion, not here.
 *
 * Cross-kind pairs (V/2, W/6, F/9) share a handshape with a digit, so a letter signed as its look-alike digit (or
 * vice versa) is graded correct. 0 already maps to the O label (vocab.handshapeLabelOf), so it needs no entry.
 *
 * Kept (2026-11-29): a fist-letter image-crop CNN (ml/handshape/train_img.py) was tried as a replacement but
 * lost to the landmark model on held-out signers (0.790 vs 0.931 overall; M 0.528 vs 0.836, N 0.628 vs 0.756),
 * so landmarks remain the best separator and these families stay. Note M->E (22) and N->T (25) are one-way
 * confusions NOT folded here, so a correct M read as E is still graded wrong — a model-accuracy limit.
 */
export const HANDSHAPE_CONFUSABLES: Readonly<Record<string, readonly string[]>> = {
  M: ["M", "N"],
  N: ["M", "N"],
  R: ["R", "U"],
  U: ["R", "U"],
  V: ["V", "2"],
  "2": ["2", "V"],
  W: ["W", "6"],
  "6": ["6", "W"],
  F: ["F", "9"],
  "9": ["9", "F"],
};

/** The handshape labels a sign may be graded as: itself plus its confusables (letters and digits). */
export function confusableLabels(label: string): readonly string[] {
  return HANDSHAPE_CONFUSABLES[label.toUpperCase()] ?? [label.toUpperCase()];
}

/** Label indices a handshape may be graded as (itself + its confusables, deduped, sorted). */
export function confusableIndices(label: string, labels: readonly string[]): number[] {
  return [...new Set(confusableLabels(label).map((c) => labels.indexOf(c)).filter((i) => i >= 0))].sort((a, b) => a - b);
}
