"""Loss functions for class-imbalanced 7-way classification.

HAM10000 is heavily imbalanced (nv ~67%, df ~1%). Two standard remedies:

1. Weighted Cross-Entropy — scale each class's loss by an inverse-frequency
   weight so rare classes are not drowned out by nv. Simple, stable.

2. Focal Loss — down-weights *easy* examples (high p_t) so the optimizer spends
   its effort on hard / rare cases. A popular alternative, but it is NOT
   automatically better; we compare both on validation, never assume.
"""
import torch
from torch import nn
from torch.nn import functional as F


def focal_loss(logits: torch.Tensor, targets: torch.Tensor,
               alpha: torch.Tensor | None = None, gamma: float = 2.0) -> torch.Tensor:
    """Multiclass focal loss (Lin et al., 2017).

    logits:  (N, C) raw scores
    targets: (N,)   integer class labels
    alpha:   optional per-class weight tensor (C,) — analogue of class weights
    gamma:   focusing parameter; 0 reduces to (weighted) cross-entropy
    """
    logp = F.log_softmax(logits, dim=1)                       # (N, C)
    p = logp.exp()
    logpt = logp.gather(1, targets.unsqueeze(1)).squeeze(1)   # (N,)
    pt = p.gather(1, targets.unsqueeze(1)).squeeze(1)         # (N,)
    focal = (1.0 - pt) ** gamma * (-logpt)                    # (N,)
    if alpha is not None:
        focal = alpha[targets] * focal
    return focal.mean()


class FocalLoss(nn.Module):
    def __init__(self, alpha: torch.Tensor | None = None, gamma: float = 2.0):
        super().__init__()
        self.register_buffer("alpha", alpha if alpha is not None else None)
        self.gamma = gamma

    def forward(self, logits, targets):
        return focal_loss(logits, targets, self.alpha, self.gamma)


def build_loss(kind: str, class_weights: torch.Tensor | None, gamma: float = 2.0):
    """Factory: 'ce' (weighted cross-entropy) or 'focal'."""
    kind = kind.lower()
    if kind in ("ce", "cross_entropy", "crossentropy"):
        return nn.CrossEntropyLoss(weight=class_weights)
    if kind == "focal":
        return FocalLoss(alpha=class_weights, gamma=gamma)
    raise ValueError(f"unknown loss kind: {kind!r} (use 'ce' or 'focal')")
