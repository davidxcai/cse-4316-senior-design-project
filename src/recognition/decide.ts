import type { AttemptResult, Item } from "./types";

/**
 * Turning sign-model logits into a lesson verdict. Pure (type-only imports) so it can be tested in Node.
 *
 * The model scores every sign it knows, not only the lesson's. Rejection is decided on that full distribution
 * first, so masking to the lesson subset can't force a guess:
 *  1. p = softmax(logits / temperature) over the whole vocabulary
 *  2. allowedMass = total p of the allowed signs (a sign with two variant labels counts both). Low = the clip
 *     looks like something outside the lesson (or like nothing) -> rejected "out-of-set"
 *  3. within the allowed signs, renormalize; top share low = torn between allowed signs -> rejected "unsure"
 *  4. otherwise the top allowed sign is the answer: correct if it is the expected one, else wrong
 *
 * Thresholds chosen with ml/eval_lessons.py on val signers (unit12_hands, 2026-11-05). On held-out test signers,
 * per lesson target: 89% of real attempts accepted, 0.3% of other lesson signs and 1.5% of never-seen signs
 * wrongly accepted.
 *
 * With allowed = [expect] only, step 3 always passes, so the outcome is correct or rejected, never wrong.
 */
export const SIGN_DECISION_DEFAULTS = {
  /** softmax temperature; >1 flattens. 1 and 1.5 scored the same (label smoothing already softens) */
  temperature: 1,
  /** reject when the allowed signs together hold less than this share of the full-vocab probability */
  minAllowedMass: 0.2,
  /** reject when the best allowed sign holds less than this share of the allowed mass */
  minShare: 0.4,
};
export type SignDecisionConfig = typeof SIGN_DECISION_DEFAULTS;

/**
 * Same rule for letters and digits (handshape model; the "logits" are log clip-averaged probabilities).
 * Letters are decided with the digit classes removed first (lessons never mix the two, and digits otherwise soak up
 * the mass of same-shaped letters: W/6, V/2, O/0); digits use the full distribution.
 * Tuned with ml/handshape/eval_thresholds.py on held-out signers. With confusable letters graded as a
 * family (confusables.ts), the class-aware re-tune (2026-11-29) picked minAllowedMass 0.2 for letters:
 *   letters A-Z   accept 95.8%, random sign accepted 1.4%    digits 1-9   98%, random sign 2.0%
 * Letter positives are ASL-HG stills grouped into pseudo-clips, so expect less on webcam.
 *
 * 2026-11-29 follow-up: a fist-letter image-crop CNN (ml/handshape/train_img.py) was tried as a replacement
 * for the confusables but LOST to the landmark model on held-out signers (0.790 vs 0.931 overall; M 0.528 vs
 * 0.836, N 0.628 vs 0.756), so the confusable families stay. Correct fist letters were still being refused as
 * "unsure" on webcam, so letter minShare is relaxed 0.4 -> 0.3 (held-out: accept 95.8% -> 96.6%, random sign
 * accepted 1.5% -> 2.3%). The worst single letter stays ~50% either way: that is a model-accuracy limit
 * (M->E, N->T one-way confusions the confusables do not fold), not a rejection-threshold limit.
 */
export const HANDSHAPE_DECISION_DEFAULTS: { letter: SignDecisionConfig; number: SignDecisionConfig } = {
  letter: { temperature: 1, minAllowedMass: 0.2, minShare: 0.3 },
  number: { temperature: 1, minAllowedMass: 0.7, minShare: 0.7 },
};

/**
 * Movement-sign models (number_motion: TEN/ELEVEN/TWELVE/THIRTEEN/FOURTEEN/FIFTEEN/OTHER; motion_letters: J/Z/OTHER).
 * The OTHER class is left out
 * of the candidates, so its probability acts as the out-of-set mass: a clip that looks like a static digit/letter
 * (or like nothing) is rejected before J/Z or 10/11 is even considered. Chosen from the held-out probability
 * margins (see ml/train_motion_*.py): correct signs hold ~0.75-0.9 of mass, static signs ~0.1.
 */
export const MOTION_DECISION_DEFAULTS: SignDecisionConfig = { temperature: 1, minAllowedMass: 0.4, minShare: 0.5 };

/**
 * The "NEXT" command detector (next.onnx: NEXT/OTHER). NEXT is the only allowed class, so minShare is moot;
 * minAllowedMass is the threshold on P(NEXT), with the OTHER class as the out-of-set mass. Picked from the
 * held-out margins in ml/train_next.py: 0.5 accepts 92% of NEXT (12/13) and wrongly accepts 5% of OTHER (2/40);
 * 0.6 accepts 77% of NEXT and 0% of OTHER. A false advance is the worse failure, but so is making the learner
 * sign NEXT twice — 0.5 is the balance. (15 train clips; treat these numbers as optimistic.)
 */
export const NEXT_DECISION_DEFAULTS: SignDecisionConfig = { temperature: 1, minAllowedMass: 0.5, minShare: 0.5 };

export interface SignCandidate {
  item: Item;
  /** indices into the model's labels (more than one when the sign has variants) */
  indices: number[];
}

/**
 * The model's own top class over its whole vocabulary (temperature 1), ignoring the allowed set and confusable
 * families. Debug/demo display only (AttemptResult.detected); never grade on it.
 */
export function topLabel(logits: ArrayLike<number>, labels: readonly string[]): { label: string; confidence: number } {
  const z = Array.from(logits);
  const max = Math.max(...z);
  const e = z.map((v) => Math.exp(v - max));
  const total = e.reduce((a, b) => a + b, 0);
  const top = e.indexOf(Math.max(...e));
  return { label: labels[top] ?? "?", confidence: total > 0 ? e[top] / total : 0 };
}

export function decideSign(
  logits: ArrayLike<number>,
  expected: SignCandidate,
  allowed: SignCandidate[],
  cfg: SignDecisionConfig = SIGN_DECISION_DEFAULTS,
): AttemptResult {
  const z = Array.from(logits, (l) => l / cfg.temperature);
  const max = Math.max(...z);
  const e = z.map((v) => Math.exp(v - max));
  const total = e.reduce((a, b) => a + b, 0);
  const p = e.map((v) => v / total);

  const prob = (c: SignCandidate) => c.indices.reduce((sum, i) => sum + p[i], 0);
  // each label counts once, on its first candidate (expected first), so duplicates can't inflate the mass
  const seen = new Set<number>();
  const cands = [expected, ...allowed]
    .map((c) => ({ ...c, indices: c.indices.filter((i) => !seen.has(i) && (seen.add(i), true)) }))
    .filter((c) => c.indices.length > 0);
  const exp = cands[0]; // expected is never emptied: it claims its labels first
  const mass = cands.reduce((s, c) => s + prob(c), 0);
  const best = cands.reduce((b, c) => (prob(c) > prob(b) ? c : b));
  const share = mass > 0 ? prob(best) / mass : 0;

  if (mass < cfg.minAllowedMass) return { verdict: "rejected", expected: expected.item, predicted: null, confidence: mass, reason: "out-of-set" };
  if (share < cfg.minShare) return { verdict: "rejected", expected: expected.item, predicted: null, confidence: share, reason: "unsure" };
  // confidence = how much of the whole distribution sits on the answer: both "inside the lesson" and "this one"
  const confidence = prob(best);
  return best === exp
    ? { verdict: "correct", expected: expected.item, predicted: best.item, confidence }
    : { verdict: "wrong", expected: expected.item, predicted: best.item, confidence };
}
