"""Evaluate a saved checkpoint on the val and test splits and write a metrics
file in the same format as training. Useful to (re)generate dashboard data for
an existing checkpoint without retraining.

Usage:
    python -m ml.evaluate_checkpoint ml/models/efficientnet_b0.pt --run-name baseline_v0
"""
import argparse
import json

import numpy as np
import torch

from .config import CONFIG_DIR, METRICS_DIR
from .data import eval_transforms, image_index, load_frame, make_loader, split_summary
from .evaluate import evaluate_loader, predict_logits
from .model import load_checkpoint


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("checkpoint")
    ap.add_argument("--run-name", default=None)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--batch-size", type=int, default=32)
    args = ap.parse_args(argv)

    device = args.device if (args.device != "cuda" or torch.cuda.is_available()) else "cpu"
    model, ckpt = load_checkpoint(args.checkpoint, device=device)
    model.to(device)
    arch = ckpt.get("arch", "efficientnet_b0")
    run_name = args.run_name or ckpt.get("model_version") or arch
    temperature = float(ckpt.get("temperature", 1.0))

    idx = image_index()
    results = {}
    for split in ("val", "test"):
        frame = load_frame(split)
        loader = make_loader(frame, idx, eval_transforms(), args.batch_size, pin_memory=device == "cuda")
        results[split] = evaluate_loader(model, loader, device)
        print(f"{split}: acc={results[split]['accuracy']:.3f} "
              f"macroF1={results[split]['macro_f1']:.3f} "
              f"mal_recall={results[split]['malignant_recall']:.3f} "
              f"auc={results[split]['macro_auc_ovr']}")

    summary = {
        "config": {"run_name": run_name, "arch": arch, "temperature": temperature,
                   "device": device, "splits": split_summary(), "evaluated_from": args.checkpoint},
        "val": results["val"],
        "test": results["test"],
    }
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    (METRICS_DIR / f"{run_name}.json").write_text(json.dumps(summary, indent=2))
    (CONFIG_DIR / f"{run_name}.json").write_text(json.dumps(summary["config"], indent=2))
    print(f"wrote metrics for {run_name}")
    return summary


if __name__ == "__main__":
    main()
