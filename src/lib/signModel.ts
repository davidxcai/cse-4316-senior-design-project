import { ort } from "./ort";
import { FEATURE_DIM, T } from "./preprocess";

/**
 * A [T=64, FEATURE_DIM=256] landmark sequence -> class logits model (sign_gru, number_motion, motion_letters).
 * All three share the same input shape and are loaded the same way.
 */
export interface SequenceModel {
  labels: string[];
  /** raw model outputs, one per label (before softmax) */
  logits(input: Float32Array): Promise<Float32Array>;
}

export async function loadSequenceModel(url: string, labelsUrl: string): Promise<SequenceModel> {
  const [session, labels] = await Promise.all([
    ort.InferenceSession.create(url),
    fetch(labelsUrl).then((r) => r.json() as Promise<string[]>),
  ]);
  const logits = async (input: Float32Array) => {
    const out = await session.run({ x: new ort.Tensor("float32", input, [1, T, FEATURE_DIM]) });
    return out.logits.data as Float32Array;
  };
  return { labels, logits };
}

export const loadSignModel = () => loadSequenceModel("/model/sign_gru.onnx", "/model/labels.json");

/** Numbers 10-15 (movement signs). Labels are number words plus "OTHER" for the reject class. */
export const loadNumberMotionModel = () => loadSequenceModel("/model/number_motion.onnx", "/model/number_motion_labels.json");

/** Moving letters J and Z (plus "OTHER" for everything else), replacing the rule-based motion check. */
export const loadMotionLettersModel = () => loadSequenceModel("/model/motion_letters.onnx", "/model/motion_letters_labels.json");

/** The "NEXT" command sign (UI control: sign NEXT to continue a lesson). Binary NEXT/OTHER detector. */
export const loadNextModel = () => loadSequenceModel("/model/next.onnx", "/model/next_labels.json");
