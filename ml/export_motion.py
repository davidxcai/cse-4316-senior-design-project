"""Export the two new movement-sign checkpoints to ONNX + labels.json for the browser.

   runs/motion_numbers.pt  -> ../public/model/number_motion.onnx + number_motion_labels.json
   runs/motion_letters.pt  -> ../public/model/motion_letters.onnx + motion_letters_labels.json

Both use the sign model's [T=64, 256] input (src/lib/preprocess.ts), so the browser loads them with the
same loader as sign_gru.onnx. Usage (from ml/): .venv/bin/python export_motion.py
"""
import json
from pathlib import Path

import torch
from train import SignGRU

OUT = Path("../public/model")
JOBS = [
    ("runs/motion_numbers/best.pt", "number_motion.onnx", "number_motion_labels.json"),
    ("runs/motion_letters/best.pt", "motion_letters.onnx", "motion_letters_labels.json"),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for ck_path, onnx_name, labels_name in JOBS:
        ck = torch.load(ck_path, map_location="cpu")
        model = SignGRU(ck["in_dim"], len(ck["classes"]))
        model.load_state_dict(ck["model"])
        model.eval()
        dummy = torch.zeros(1, 64, ck["in_dim"])
        torch.onnx.export(model, dummy, str(OUT / onnx_name), input_names=["x"], output_names=["logits"],
                          opset_version=17, dynamo=False)
        json.dump(ck["classes"], open(OUT / labels_name, "w"))
        print(f"{onnx_name}: classes={ck['classes']}  in_dim={ck['in_dim']}")


if __name__ == "__main__":
    main()
