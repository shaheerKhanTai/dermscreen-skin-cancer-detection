"""Train the lesion classifier (ResNet50 or EfficientNet-B0).

Features: weighted cross-entropy or focal loss, AdamW, cosine LR schedule with
warmup, early stopping, best-by-macro-F1 checkpointing, temperature calibration
on the validation split, and reproducible artifacts (weights + config + metrics).

Usage examples:
    python -m ml.train --arch efficientnet_b0 --epochs 8 --unfreeze
    python -m ml.train --arch resnet50 --epochs 8 --unfreeze --loss focal
    python -m ml.train --arch efficientnet_b0 --loss ce --epochs 12 --unfreeze --run-name enet_ft_v1
    python -m ml.train --sample 1500 --epochs 1          # quick smoke test
"""
import argparse
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .config import (CLASSES, CONFIG_DIR, METRICS_DIR, MODELS_DIR,
                     SUPPORTED_ARCHS)
from .data import (class_weights, eval_transforms, image_index, load_frame,
                   make_loader, split_summary, train_transforms)
from .evaluate import evaluate_loader, fit_temperature, predict_logits
from .losses import build_loss
from .model import build_model, head_parameters, backbone_parameters, save_checkpoint


def pick_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def set_seed(seed: int):
    torch.manual_seed(seed)
    np.random.seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _warmup_cosine(opt, warmup_steps: int, total_steps: int, base_lr: float):
    """Linear warmup then cosine decay to ~0. Returns a LambdaLR scheduler."""
    def fn(step):
        if step < warmup_steps:
            return (step + 1) / max(warmup_steps, 1)
        progress = (step - warmup_steps) / max(total_steps - warmup_steps, 1)
        return 0.5 * (1 + math.cos(math.pi * min(progress, 1.0)))
    return torch.optim.lr_scheduler.LambdaLR(opt, fn)


def run_epoch(model, loader, device, optimizer=None, loss_fn=None, scheduler=None):
    train = optimizer is not None
    model.train(train)
    total_loss, n, correct = 0.0, 0, 0
    with torch.set_grad_enabled(train):
        for xb, yb in loader:
            xb, yb = xb.to(device), yb.to(device)
            out = model(xb)
            loss = loss_fn(out, yb)
            if train:
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                if scheduler is not None:
                    scheduler.step()
            total_loss += loss.item() * len(xb)
            n += len(xb)
            correct += (out.argmax(1) == yb).sum().item()
    return total_loss / max(n, 1), correct / max(n, 1)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Train a skin-lesion classifier.")
    ap.add_argument("--arch", default="efficientnet_b0", choices=SUPPORTED_ARCHS)
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--lr", type=float, default=3e-4,
                    help="head LR; backbone uses lr/10 when unfrozen")
    ap.add_argument("--weight-decay", type=float, default=1e-4)
    ap.add_argument("--unfreeze", action="store_true", help="fine-tune the whole backbone")
    ap.add_argument("--loss", default="ce", choices=["ce", "focal"])
    ap.add_argument("--focal-gamma", type=float, default=2.0)
    ap.add_argument("--warmup-frac", type=float, default=0.05)
    ap.add_argument("--patience", type=int, default=4, help="early-stopping patience (epochs)")
    ap.add_argument("--sample", type=int, default=0, help="cap train rows (quick runs)")
    ap.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--num-workers", type=int, default=0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--run-name", default=None)
    ap.add_argument("--from-checkpoint", default=None,
                    help="initialise weights from an existing checkpoint (fine-tune)")
    args = ap.parse_args(argv)

    set_seed(args.seed)
    torch.set_num_threads(args.threads)
    device = pick_device()
    run_name = args.run_name or f"{args.arch}_{args.loss}_{'ft' if args.unfreeze else 'head'}"
    print(f"run={run_name} arch={args.arch} device={device} threads={torch.get_num_threads()} "
          f"unfreeze={args.unfreeze} loss={args.loss}")

    idx = image_index()
    tr = load_frame("train")
    va = load_frame("val")
    if args.sample and args.sample < len(tr):
        tr = tr.sample(args.sample, random_state=args.seed).reset_index(drop=True)

    print(f"train={len(tr)} val={len(va)} classes={CLASSES}")
    pin = device == "cuda"
    train_loader = make_loader(tr, idx, train_transforms(True), args.batch_size,
                               shuffle=True, num_workers=args.num_workers, pin_memory=pin)
    val_loader = make_loader(va, idx, eval_transforms(), args.batch_size,
                             num_workers=args.num_workers, pin_memory=pin)

    model = build_model(arch=args.arch, freeze_backbone=not args.unfreeze).to(device)
    if args.from_checkpoint:
        ckpt = torch.load(args.from_checkpoint, map_location=device, weights_only=False)
        model.load_state_dict(ckpt["state_dict"])
        print(f"initialised weights from {args.from_checkpoint}")

    # discriminative learning rates: gentle on a pretrained backbone, full on the head
    backbone_params = [p for p in backbone_parameters(model) if p.requires_grad]
    head_params = list(head_parameters(model))
    groups = [{"params": head_params, "lr": args.lr}]
    if backbone_params:
        groups.append({"params": backbone_params, "lr": args.lr / 10})
    optimizer = torch.optim.AdamW(groups, weight_decay=args.weight_decay)

    steps_per_epoch = len(train_loader)
    total_steps = steps_per_epoch * args.epochs
    warmup_steps = int(total_steps * args.warmup_frac)
    scheduler = _warmup_cosine(optimizer, warmup_steps, total_steps, args.lr)

    weights = class_weights().to(device)
    loss_fn = build_loss(args.loss, weights, args.focal_gamma)
    print("class weights:", {c: round(float(w), 3) for c, w in zip(CLASSES, weights)})

    ckpt_path = MODELS_DIR / f"{run_name}.pt"
    t0 = time.time()
    best_f1, best_epoch, bad_epochs, history = -1.0, 0, 0, []

    for ep in range(1, args.epochs + 1):
        tl, ta = run_epoch(model, train_loader, device, optimizer, loss_fn, scheduler)
        m = evaluate_loader(model, val_loader, device)
        elapsed = time.time() - t0
        print(f"epoch {ep}/{args.epochs}  train_loss={tl:.4f} acc={ta:.3f} | "
              f"val_acc={m['accuracy']:.3f} macroF1={m['macro_f1']:.3f} "
              f"auc={m.get('macro_auc_ovr')} mal_recall={m['malignant_recall']:.3f} "
              f"({elapsed:.0f}s)")
        history.append({
            "epoch": ep, "train_loss": tl, "train_acc": ta,
            "val_acc": m["accuracy"], "val_macro_f1": m["macro_f1"],
            "val_auc": m.get("macro_auc_ovr"),
            "val_malignant_recall": m["malignant_recall"],
        })

        if m["macro_f1"] > best_f1:
            best_f1, best_epoch, bad_epochs = m["macro_f1"], ep, 0
            save_checkpoint(model, ckpt_path, arch=args.arch, extra={
                "epoch": ep, "best_macro_f1": best_f1, "run_name": run_name,
                "loss": args.loss, "unfreeze": args.unfreeze,
            })
            print(f"  -> saved new best (macroF1={best_f1:.3f})")
        else:
            bad_epochs += 1
            if bad_epochs >= args.patience:
                print(f"early stopping: no improvement for {args.patience} epochs")
                break

    # ---- restore best weights, then calibrate + produce final reports ----
    best_state = torch.load(ckpt_path, map_location=device, weights_only=False)
    model.load_state_dict(best_state["state_dict"])
    model.eval()

    val_logits, val_y = predict_logits(model, val_loader, device)
    temperature = fit_temperature(val_logits, val_y)

    val_metrics = evaluate_loader(model, val_loader, device)
    test = load_frame("test")
    test_loader = make_loader(test, idx, eval_transforms(), args.batch_size,
                              num_workers=args.num_workers, pin_memory=pin)
    test_metrics = evaluate_loader(model, test_loader, device)

    # augment checkpoint with calibration + final eval so inference can use it
    best_state["temperature"] = temperature
    best_state["classes"] = CLASSES
    best_state["arch"] = args.arch
    best_state["model_version"] = run_name
    torch.save(best_state, ckpt_path)

    dt = time.time() - t0
    config = {
        "run_name": run_name, "arch": args.arch, "loss": args.loss,
        "focal_gamma": args.focal_gamma if args.loss == "focal" else None,
        "unfreeze": args.unfreeze, "epochs_run": len(history), "epochs_max": args.epochs,
        "batch_size": args.batch_size, "lr": args.lr, "weight_decay": args.weight_decay,
        "seed": args.seed, "best_epoch": best_epoch, "temperature": temperature,
        "device": device, "train_seconds": round(dt, 1),
        "n_train": len(tr), "n_val": len(va), "n_test": len(test),
        "classes": CLASSES, "img_size": 224, "mean": [0.485, 0.456, 0.406],
        "std": [0.229, 0.224, 0.225], "splits": split_summary(),
        "history": history,
    }
    summary = {"config": config, "val": val_metrics, "test": test_metrics,
               "class_weights": {c: float(w) for c, w in zip(CLASSES, weights)}}

    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    (METRICS_DIR / f"{run_name}.json").write_text(json.dumps(summary, indent=2))
    (CONFIG_DIR / f"{run_name}.json").write_text(json.dumps(config, indent=2))

    print(f"\nDONE in {dt/60:.1f} min  checkpoint={ckpt_path}  temperature={temperature:.3f}")
    print(f"VAL   macroF1={val_metrics['macro_f1']:.3f} mal_recall={val_metrics['malignant_recall']:.3f}")
    print(f"TEST  macroF1={test_metrics['macro_f1']:.3f} acc={test_metrics['accuracy']:.3f} "
          f"mal_recall={test_metrics['malignant_recall']:.3f} auc={test_metrics['macro_auc_ovr']}")
    return summary


if __name__ == "__main__":
    main()
