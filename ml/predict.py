"""Inference: predict one image, return calibrated probabilities, an abstention
recommendation, and an (optional) Grad-CAM heatmap encoded as base64 PNG.

This module is the single source of truth for inference and is imported by the
FastAPI service. The model is loaded once per Predictor instance.
"""
import base64
import io

import numpy as np
import torch
from PIL import Image

from .config import (CLASSES, CLASS_LONG, CLASS_TO_IDX, IMG_SIZE, MALIGNANT,
                     MALIGNANT_IDX, MEAN, MODELS_DIR, STD)
from .model import DEFAULT_ARCH, gradcam_target_layer, load_checkpoint

# Below this (calibrated) top-class probability we abstain and refer to a clinician.
ABSTAIN_THRESHOLD = 0.55
# Only *flag* malignancy above this probability to keep false alarms in check.
MALIGNANT_ALERT_THRESHOLD = 0.50

DEFAULT_CHECKPOINT = MODELS_DIR / "efficientnet_b0.pt"


def _preprocess(img: Image.Image) -> torch.Tensor:
    from torchvision import transforms
    tfm = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    return tfm(img.convert("RGB")).unsqueeze(0)


class GradCAM:
    """Hooks the last conv feature map of the backbone."""

    def __init__(self, model: torch.nn.Module, target_layer: torch.nn.Module):
        self.model = model
        self.grads = None
        self.acts = None
        target_layer.register_forward_hook(self._fwd)
        target_layer.register_full_backward_hook(self._bwd)

    def _fwd(self, _m, _i, out):
        self.acts = out.detach()

    def _bwd(self, _m, _gi, go):
        self.grads = go[0].detach()

    def __call__(self, x: torch.Tensor, class_idx: int) -> np.ndarray:
        self.model.eval()
        x = x.clone().requires_grad_(True)
        logits = self.model(x)
        self.model.zero_grad()
        logits[0, class_idx].backward()
        w = self.grads.mean(dim=(2, 3), keepdim=True)        # GAP of gradients
        cam = (w * self.acts).sum(dim=1).squeeze(0)          # weighted sum
        cam = torch.relu(cam).numpy()
        if cam.max() > 0:
            cam = cam / cam.max()
        return cam


def overlay_heatmap(img: Image.Image, cam: np.ndarray, size: int = IMG_SIZE) -> Image.Image:
    """Blend a JET heatmap over the resized image."""
    import matplotlib.cm as cm
    arr = np.array(img.convert("RGB").resize((size, size))) / 255.0
    cam = np.array(Image.fromarray((cam * 255).astype(np.uint8)).resize(
        (size, size), Image.BILINEAR)) / 255.0
    hm = cm.jet(cam)[..., :3]
    out = np.clip(0.55 * arr + 0.45 * hm, 0, 1)
    return Image.fromarray((out * 255).astype(np.uint8))


def image_to_base64_png(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _temperature_softmax(logits: torch.Tensor, T: float) -> np.ndarray:
    z = (logits / max(T, 1e-3)).numpy()[0]
    z = z - z.max()
    e = np.exp(z)
    return e / e.sum()


class Predictor:
    """Loads a checkpoint once; call .predict() repeatedly."""

    def __init__(self, checkpoint=DEFAULT_CHECKPOINT, device="cpu"):
        self.device = device
        self.model, self.ckpt = load_checkpoint(checkpoint, device=device)
        self.model.to(device)
        self.arch = self.ckpt.get("arch", DEFAULT_ARCH)
        self.classes = self.ckpt.get("classes", CLASSES)
        self.temperature = float(self.ckpt.get("temperature", 1.0))
        self.model_version = self.ckpt.get("model_version", self.arch)
        self.cam = GradCAM(self.model, gradcam_target_layer(self.model, self.arch))

    @torch.no_grad()
    def _probs(self, x):
        logits = self.model(x.to(self.device))
        return _temperature_softmax(logits.cpu(), self.temperature)

    def predict(self, img: Image.Image, explain: bool = True) -> dict:
        x = _preprocess(img)
        probs = self._probs(x)
        order = np.argsort(probs)[::-1]
        top_idx = int(order[0])
        top_label = self.classes[top_idx]
        conf = float(probs[top_idx])

        ranked = [{
            "class": self.classes[i],
            "name": CLASS_LONG.get(self.classes[i], self.classes[i]),
            "prob": float(probs[i]),
        } for i in order]

        mal_prob = float(sum(probs[CLASS_TO_IDX[c]] for c in MALIGNANT))
        abstain = conf < ABSTAIN_THRESHOLD

        if mal_prob >= MALIGNANT_ALERT_THRESHOLD:
            urgency = "malignant-suspected"
        elif abstain:
            urgency = "uncertain"
        else:
            urgency = "likely-benign"

        result = {
            "top_class": top_label,
            "top_name": CLASS_LONG.get(top_label, top_label),
            "confidence": conf,
            "scores": {c: float(probs[CLASS_TO_IDX[c]]) for c in CLASSES},
            "ranked": ranked,
            "malignant_prob": mal_prob,
            "abstain": abstain,
            "urgency": urgency,
            "temperature": self.temperature,
            "model_version": self.model_version,
            "gradcam": None,
        }
        if explain:
            cam = self.cam(x, top_idx)
            result["gradcam"] = image_to_base64_png(overlay_heatmap(img, cam))
        return result
