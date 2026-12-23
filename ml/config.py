"""Central configuration for the skin-lesion classifier.

Everything that must stay consistent between *training* and *inference*
(class order, image size, normalization, paths) lives here, so a checkpoint
can always be reproduced from its saved metadata.
"""
from pathlib import Path

# ---- canonical class order (index -> label). Never reorder: checkpoints and
# ---- stored predictions depend on this mapping.
CLASSES = ["nv", "mel", "bkl", "bcc", "akiec", "vasc", "df"]
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}
CLASS_LONG = {
    "nv": "Melanocytic nevus",
    "mel": "Melanoma",
    "bkl": "Benign keratosis",
    "bcc": "Basal cell carcinoma",
    "akiec": "Actinic keratosis",
    "vasc": "Vascular lesion",
    "df": "Dermatofibroma",
}
# Classes treated as malignant for the "malignant-as-a-group" risk flag.
MALIGNANT = {"mel", "bcc", "akiec"}
MALIGNANT_IDX = [CLASS_TO_IDX[c] for c in MALIGNANT]

# ---- preprocessing (ImageNet stats: both backbones are ImageNet-pretrained)
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
IMG_SIZE = 224

# ---- filesystem paths (ml/ lives directly under the repo root)
ROOT = Path(__file__).resolve().parents[1]
SPLITS_CSV = ROOT / "datasets" / "processed" / "splits.csv"
MISSING_CSV = ROOT / "datasets" / "processed" / "missing_images.csv"
RAW_DIR = ROOT / "datasets" / "raw"
MODELS_DIR = ROOT / "ml" / "models"
METRICS_DIR = MODELS_DIR / "metrics"
CONFIG_DIR = MODELS_DIR / "config"

SUPPORTED_ARCHS = ("efficientnet_b0", "resnet50")
