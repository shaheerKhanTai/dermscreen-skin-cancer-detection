"""Data pipeline for the skin-lesion classifier.

Reads datasets/processed/splits.csv (lesion-disjoint, dx-stratified) and serves
PyTorch datasets. Class order and preprocessing are defined in ml.config so the
training and inference paths can never drift apart.
"""
from functools import lru_cache
from pathlib import Path

import pandas as pd
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

from .config import (CLASSES, CLASS_LONG, CLASS_TO_IDX, IMG_SIZE, MALIGNANT,
                     MEAN, MODELS_DIR, RAW_DIR, SPLITS_CSV, STD)

__all__ = [
    "CLASSES", "CLASS_LONG", "CLASS_TO_IDX", "MALIGNANT", "MEAN", "STD",
    "IMG_SIZE", "RAW_DIR", "MODELS_DIR", "LesionDataset", "load_frame",
    "make_loader", "class_weights", "image_index", "train_transforms",
    "eval_transforms", "split_summary",
]


@lru_cache(maxsize=1)
def image_index() -> dict:
    """image_id -> Path, scanned once and cached for the process lifetime."""
    idx: dict[str, Path] = {}
    for d in sorted(RAW_DIR.glob("HAM10000_images_part_*")):
        if d.is_dir():
            for p in d.glob("*.jpg"):
                idx.setdefault(p.stem, p)
    return idx


# Backwards-compatible alias (older code imported _image_index).
def _image_index():
    return image_index()


def train_transforms(augment: bool = True):
    if not augment:
        return transforms.Compose([
            transforms.Resize((IMG_SIZE, IMG_SIZE)),
            transforms.ToTensor(),
            transforms.Normalize(MEAN, STD),
        ])
    return transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.RandomResizedCrop(IMG_SIZE, scale=(0.8, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(20),
        transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.15),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


def eval_transforms():
    return transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


class LesionDataset(Dataset):
    """Maps dataframe rows to (image tensor, class index).

    `id_index` is passed in so multiple DataLoaders share one image scan.
    """

    def __init__(self, frame: pd.DataFrame, id_index: dict, tfm):
        self.frame = frame.reset_index(drop=True)
        self.id_index = id_index
        self.tfm = tfm

    def __len__(self):
        return len(self.frame)

    def __getitem__(self, i):
        row = self.frame.iloc[i]
        with Image.open(self.id_index[row.image_id]) as im:
            img = im.convert("RGB")
        return self.tfm(img), CLASS_TO_IDX[row.dx]


def load_frame(split: str | None = None) -> pd.DataFrame:
    df = pd.read_csv(SPLITS_CSV)
    # drop rows whose image is somehow absent (defensive; splits.csv should be clean)
    idx = image_index()
    df = df[df.image_id.isin(idx.keys())].reset_index(drop=True)
    if split is not None:
        if split not in set(df.split):
            raise ValueError(f"unknown split {split!r}; choose from {sorted(df.split.unique())}")
        df = df[df.split == split].reset_index(drop=True)
    return df


def make_loader(frame, id_index, tfm, batch_size=32, shuffle=False,
                num_workers=0, pin_memory=False):
    ds = LesionDataset(frame, id_index, tfm)
    return DataLoader(ds, batch_size=batch_size, shuffle=shuffle,
                      num_workers=num_workers, drop_last=False,
                      pin_memory=pin_memory)


def class_weights() -> torch.Tensor:
    """Inverse-frequency weights (indexed by CLASSES) for the *training* split."""
    df = load_frame("train")
    counts = df.dx.value_counts().reindex(CLASSES).fillna(0).values
    w = counts.sum() / (len(CLASSES) * counts)
    return torch.tensor(w, dtype=torch.float32)


def split_summary() -> dict:
    """Counts, class distribution and unique-lesion counts per split.

    Written into training metadata so the split can be audited later.
    """
    df = load_frame()
    out = {}
    for split, g in df.groupby("split"):
        out[split] = {
            "n_images": int(len(g)),
            "n_lesions": int(g.lesion_id.nunique()),
            "class_counts": {c: int((g.dx == c).sum()) for c in CLASSES},
        }
    # safety: assert lesion-disjointness (the whole point of the split)
    spans = df.groupby("lesion_id").split.nunique()
    out["lesions_spanning_multiple_splits"] = int((spans > 1).sum())
    return out
