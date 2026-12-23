"""Dataset integrity audit for HAM10000.

Checks metadata vs. the images actually on disk and writes a JSON report plus a
clean CSV of valid records. Never modifies the original dataset.

Usage:
    python -m ml.integrity            # audit + write reports to datasets/processed/
    python -m ml.integrity --limit-images 500   # faster (sample for dimension check)

Reports:
    datasets/processed/integrity_report.json
    datasets/processed/missing_images.csv  (image_id, lesion_id, dx, dataset)
    datasets/processed/invalid_images.csv  (unreadable / cannot decode)
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import pandas as pd
from PIL import Image

from .config import CLASSES, MISSING_CSV, RAW_DIR, ROOT

META_CANDIDATES = [
    ROOT / "datasets" / "metadata" / "HAM10000_metadata.csv",
    ROOT / "datasets" / "metadata" / "HAM10000_metadata.tab",
    ROOT / "datasets" / "HAM10000_metadata.csv",
]


def find_metadata() -> Path:
    for p in META_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("HAM10000 metadata not found; looked in: "
                            + ", ".join(str(p) for p in META_CANDIDATES))


def scan_images() -> dict:
    """image_id -> Path for every .jpg under the part_* folders."""
    idx = {}
    dupes = []
    for d in sorted(RAW_DIR.glob("HAM10000_images_part_*")):
        if not d.is_dir():
            continue
        for p in d.glob("*.jpg"):
            if p.stem in idx:
                dupes.append(p.stem)
            idx.setdefault(p.stem, p)
    return idx, dupes


def check_dimensions(paths: list[Path]) -> dict:
    """Sample image dimensions; flag unreadable files."""
    sizes = defaultdict(int)
    unreadable = []
    for p in paths:
        try:
            with Image.open(p) as im:
                sizes[im.size] += 1
        except Exception:
            unreadable.append(p.stem)
    return {"dimensions": {f"{w}x{h}": n for (w, h), n in sizes.items()},
            "unreadable": unreadable}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit HAM10000 dataset integrity.")
    ap.add_argument("--limit-images", type=int, default=0,
                    help="max images to open for a dimension check (0 = all)")
    args = ap.parse_args(argv)

    meta_path = find_metadata()
    meta = pd.read_csv(meta_path)
    idx, dupes = scan_images()

    present_ids = set(idx)
    meta_ids = set(meta.image_id)
    missing = meta[~meta.image_id.isin(present_ids)].copy()
    extra = present_ids - meta_ids

    # dimensions on a sample (opening 9k images is slow)
    sample_paths = list(idx.values())
    if args.limit_images and args.limit_images < len(sample_paths):
        sample_paths = sample_paths[: args.limit_images]
    dims = check_dimensions(sample_paths)

    report = {
        "metadata_file": str(meta_path),
        "metadata_records": int(len(meta)),
        "images_on_disk": int(len(idx)),
        "missing_images": int(len(missing)),
        "extra_images_not_in_metadata": int(len(extra)),
        "duplicate_image_ids_on_disk": int(len(dupes)),
        "malformed_rows": int(meta.image_id.isna().sum() + meta.dx.isna().sum()),
        "missing_age_values": int(meta.age.isna().sum()),
        "unique_lesions": int(meta.lesion_id.nunique()),
        "lesions_with_multiple_images": int((meta.lesion_id.value_counts() > 1).sum()),
        "class_distribution_metadata": {c: int((meta.dx == c).sum()) for c in CLASSES},
        "class_distribution_available": {
            c: int((meta.dx == c).sum() and meta[meta.image_id.isin(present_ids)].dx.eq(c).sum())
            for c in CLASSES
        },
        "image_dimensions_sample": dims["dimensions"],
        "unreadable_images": dims["unreadable"],
        "dimension_check_sampled": bool(args.limit_images),
    }

    out_dir = ROOT / "datasets" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "integrity_report.json").write_text(json.dumps(report, indent=2))

    if len(missing):
        missing_cols = [c for c in ["image_id", "lesion_id", "dx", "dataset"] if c in missing]
        missing[missing_cols].to_csv(MISSING_CSV, index=False)

    if dims["unreadable"]:
        pd.DataFrame({"image_id": dims["unreadable"]}).to_csv(
            out_dir / "invalid_images.csv", index=False)

    # human-readable console summary
    print("=== HAM10000 integrity report ===")
    for k, v in report.items():
        if isinstance(v, dict):
            print(f"{k}: {v}")
        else:
            print(f"{k}: {v}")
    print(f"\nwrote {out_dir / 'integrity_report.json'}")
    return report


if __name__ == "__main__":
    main()
