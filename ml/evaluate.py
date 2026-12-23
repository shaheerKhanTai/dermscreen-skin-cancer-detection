"""Evaluation metrics focused on what matters clinically: macro-F1, per-class
recall (especially melanoma), specificity, one-vs-rest ROC-AUC, plus a
confusion matrix. Also provides temperature-scaling calibration.
"""
import numpy as np
import torch
from sklearn.metrics import (confusion_matrix, f1_score, roc_auc_score,
                             precision_recall_fscore_support)

from .config import CLASSES, MALIGNANT_IDX


@torch.no_grad()
def predict_probs(model, loader, device):
    model.eval()
    probs, ys = [], []
    for xb, yb in loader:
        xb = xb.to(device)
        logits = model(xb)
        probs.append(torch.softmax(logits, dim=1).cpu().numpy())
        ys.append(yb.numpy())
    return np.concatenate(probs), np.concatenate(ys)


@torch.no_grad()
def predict_logits(model, loader, device):
    model.eval()
    logits, ys = [], []
    for xb, yb in loader:
        logits.append(model(xb.to(device)).cpu().numpy())
        ys.append(yb.numpy())
    return np.concatenate(logits), np.concatenate(ys)


def _specificity_from_cm(cm: np.ndarray) -> list[float]:
    """Per-class specificity = TN / (TN + FP) from a confusion matrix."""
    total = cm.sum()
    out = []
    for i in range(cm.shape[0]):
        tp = cm[i, i]
        fn = cm[i, :].sum() - tp
        fp = cm[:, i].sum() - tp
        tn = total - tp - fn - fp
        out.append(float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0)
    return out


def _macro_auc(probs: np.ndarray, y: np.ndarray):
    """One-vs-rest macro ROC-AUC; None if any class is absent from y."""
    present = np.unique(y)
    if len(present) < probs.shape[1]:
        # ROC-AUC is undefined for a class with no positives in this split
        return None
    try:
        return float(roc_auc_score(y, probs, multi_class="ovr", average="macro"))
    except ValueError:
        return None


def evaluate_loader(model, loader, device) -> dict:
    probs, y = predict_probs(model, loader, device)
    yhat = probs.argmax(1)
    p, r, f1, sup = precision_recall_fscore_support(
        y, yhat, labels=list(range(len(CLASSES))), zero_division=0)
    cm = confusion_matrix(y, yhat, labels=list(range(len(CLASSES))))
    spec = _specificity_from_cm(cm)

    per_class = {
        CLASSES[i]: {
            "precision": float(p[i]),
            "recall": float(r[i]),
            "specificity": float(spec[i]),
            "f1": float(f1[i]),
            "support": int(sup[i]),
        }
        for i in range(len(CLASSES))
    }

    # malignant-as-a-group recall: fraction of true malignant lesions that the
    # model flagged as *any* malignant class (the clinically costly miss).
    true_mal = np.isin(y, MALIGNANT_IDX)
    pred_mal = np.isin(yhat, MALIGNANT_IDX)
    malignant_recall = float(true_mal[pred_mal].sum() / max(true_mal.sum(), 1))
    # how often we *raise* the malignant flag (false-alarm rate context)
    malignant_flag_rate = float(pred_mal.mean())

    return {
        "accuracy": float((yhat == y).mean()),
        "macro_f1": float(f1_score(y, yhat, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y, yhat, average="weighted", zero_division=0)),
        "macro_auc_ovr": _macro_auc(probs, y),
        "malignant_recall": malignant_recall,
        "malignant_flag_rate": malignant_flag_rate,
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
        # kept so the API can serve reliability info without re-running
        "n": int(len(y)),
    }


# ---------------------------------------------------------------------------
# Temperature scaling (Guo et al., 2017) — one scalar that makes the model's
# confidences better calibrated. Fit on validation logits (never on test).
# ---------------------------------------------------------------------------
def fit_temperature(logits: np.ndarray, y: np.ndarray) -> float:
    """Return the temperature T minimising NLL on (logits, y)."""
    import torch.nn.functional as F

    lg = torch.tensor(logits, dtype=torch.float32)
    tgt = torch.tensor(y, dtype=torch.long)
    T = torch.nn.Parameter(torch.ones(1))
    opt = torch.optim.LBFGS([T], lr=0.1, max_iter=100)

    def closure():
        opt.zero_grad()
        loss = F.cross_entropy(lg / T, tgt)
        loss.backward()
        return loss

    opt.step(closure)
    return float(max(T.item(), 1e-3))


def apply_temperature(probs: np.ndarray, T: float, log_eps: float = 1e-12) -> np.ndarray:
    """Re-softmax calibrated probabilities from probabilities (approx: re-base logits)."""
    logits = np.log(np.clip(probs, log_eps, 1.0)) / T
    logits -= logits.max(axis=1, keepdims=True)
    e = np.exp(logits)
    return e / e.sum(axis=1, keepdims=True)
