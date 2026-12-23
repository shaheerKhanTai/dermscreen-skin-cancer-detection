"""Model definition + checkpoint I/O.

Supports EfficientNet-B0 (primary) and ResNet50 (baseline), both ImageNet-
pretrained with a fresh 7-way head. The backbone may be frozen (fast head-only
training) or unfrozen (full fine-tune). A single factory keeps training,
evaluation and inference consistent.
"""
from pathlib import Path

import torch
from torch import nn
from torchvision import models

from .config import CLASSES, MODELS_DIR, SUPPORTED_ARCHS

DEFAULT_ARCH = "efficientnet_b0"


def _build_efficientnet_b0(num_classes: int, pretrained: bool):
    weights = "DEFAULT" if pretrained else None
    m = models.efficientnet_b0(weights=weights)
    in_f = m.classifier[1].in_features
    m.classifier[1] = nn.Linear(in_f, num_classes)
    return m


def _build_resnet50(num_classes: int, pretrained: bool):
    weights = "DEFAULT" if pretrained else None
    m = models.resnet50(weights=weights)
    in_f = m.fc.in_features
    m.fc = nn.Linear(in_f, num_classes)
    return m


_BUILDERS = {
    "efficientnet_b0": _build_efficientnet_b0,
    "resnet50": _build_resnet50,
}


def build_model(arch: str = DEFAULT_ARCH, freeze_backbone: bool = True,
                num_classes: int = len(CLASSES), pretrained: bool = True) -> nn.Module:
    if arch not in _BUILDERS:
        raise ValueError(f"unsupported arch {arch!r}; choose from {SUPPORTED_ARCHS}")
    m = _BUILDERS[arch](num_classes, pretrained)
    if freeze_backbone:
        for name, p in m.named_parameters():
            # keep only the final classifier trainable
            if _is_head_param(arch, name):
                continue
            p.requires_grad = False
    return m


def _is_head_param(arch: str, name: str) -> bool:
    if arch == "efficientnet_b0":
        return name.startswith("classifier")
    if arch == "resnet50":
        return name.startswith("fc")
    return True


def backbone_parameters(model: nn.Module):
    """Parameters excluding the classifier head (for discriminative LRs)."""
    return [p for n, p in model.named_parameters()
            if "classifier" not in n and not n.startswith("fc")]


def head_parameters(model: nn.Module):
    return [p for n, p in model.named_parameters()
            if "classifier" in n or n.startswith("fc")]


def gradcam_target_layer(model: nn.Module, arch: str = DEFAULT_ARCH) -> nn.Module:
    """Last convolutional block: the feature map Grad-CAM should hook."""
    if arch == "efficientnet_b0":
        return model.features[-1]
    if arch == "resnet50":
        return model.layer4[-1]
    raise ValueError(f"no Grad-CAM target for arch {arch!r}")


def save_checkpoint(model: nn.Module, path=None, extra: dict | None = None,
                    arch: str = DEFAULT_ARCH):
    path = Path(path) if path else MODELS_DIR / f"{arch}.pt"
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "state_dict": model.state_dict(),
        "classes": CLASSES,
        "arch": arch,
        **(extra or {}),
    }, path)
    return path


def load_checkpoint(path, device="cpu", arch: str | None = None):
    """Load weights and rebuild the model.

    `arch` may be omitted if the checkpoint stored it (all new checkpoints do).
    """
    ckpt = torch.load(path, map_location=device, weights_only=False)
    resolved_arch = arch or ckpt.get("arch", DEFAULT_ARCH)
    classes = ckpt.get("classes", CLASSES)
    model = build_model(arch=resolved_arch, freeze_backbone=False,
                        num_classes=len(classes), pretrained=False)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, ckpt


# Backwards-compatible default checkpoint handle.
CHECKPOINT = MODELS_DIR / "efficientnet_b0.pt"
