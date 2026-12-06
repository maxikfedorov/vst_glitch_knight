#!/usr/bin/env python3
"""Prepare the horizontal GitHub-Release banner.

Reads the newest ``user/media/releases/release_banner*`` source, composites
RGBA on ``#0F1115``, resizes to exactly 1600 px width with LANCZOS, encodes
TrueColor RGB WebP (method=6) inside a 450 KB budget and writes a numeric
telemetry JSON.  No vision model is used; every check is Pillow/NumPy.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / "user" / "media" / "releases"
OUT_DIR = ROOT / "docs" / "images" / "releases"
REPORTS = ROOT / "docs" / "reports"
METRICS = REPORTS / "release_banner_metrics.json"

WIDTH = 1600
BUDGET = 450 * 1024
BG = (15, 17, 21)          # #0F1115
QUALITIES = (92, 88, 85, 82, 80)
SUPPORTED = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def tag_safe(tag: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", tag.lower()).strip("_")


def find_source(explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit)
        if not p.is_absolute():
            p = ROOT / p
        if not p.exists():
            raise FileNotFoundError(p)
        return p
    files = [p for p in SRC_DIR.glob("release_banner*")
             if p.is_file() and p.suffix.lower() in SUPPORTED]
    if not files:
        raise FileNotFoundError(f"no release_banner* in {SRC_DIR}")
    return max(files, key=lambda p: p.stat().st_mtime)


def tag_from_source(path: Path) -> str:
    m = re.search(r"(v\d+(?:[._]\d+)*)", path.stem, re.IGNORECASE)
    if m:
        return m.group(1).replace("_", ".")
    return "v1.1.1"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=None)
    ap.add_argument("--tag", default=None)
    args = ap.parse_args()

    src = find_source(args.source)
    tag = args.tag or tag_from_source(src)
    safe = tag_safe(tag)

    im = Image.open(src)              # format by signature, not extension
    src_format, src_mode, src_size = im.format, im.mode, im.size
    if im.mode in ("RGBA", "LA") or "transparency" in im.info:
        rgba = im.convert("RGBA")
        im = Image.alpha_composite(
            Image.new("RGBA", rgba.size, BG + (255,)), rgba)
    im = im.convert("RGB")

    height = int(round(src_size[1] * WIDTH / src_size[0]))
    resized = im.resize((WIDTH, height), Image.Resampling.LANCZOS)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"release_{safe}_banner.webp"

    chosen_q, chosen_bytes = None, None
    for q in QUALITIES:
        resized.save(out, "WEBP", quality=q, method=6)
        if out.stat().st_size < BUDGET:
            chosen_q, chosen_bytes = q, out.stat().st_size
            break
    if chosen_q is None:
        chosen_q = QUALITIES[-1]
        chosen_bytes = out.stat().st_size

    check = Image.open(out)
    check.load()
    arr = np.asarray(check.convert("RGB"), dtype=np.float64)
    luma = arr.mean(axis=2)
    ratio_src = src_size[0] / src_size[1]
    ratio_out = check.width / check.height
    ratio_dev_pct = abs(ratio_out - ratio_src) / ratio_src * 100.0
    checks = {
        "mode_rgb": check.mode == "RGB",
        "format_webp": check.format == "WEBP",
        "width_1600": check.width == WIDTH,
        "under_450kb": chosen_bytes < BUDGET,
        "non_empty_std": float(luma.std()) > 25.0,
        "aspect_deviation_lt_0_1pct": ratio_dev_pct < 0.1,
    }
    metrics = {
        "tag": tag,
        "tag_safe": safe,
        "source": str(src.relative_to(ROOT)),
        "source_format": src_format,
        "source_mode": src_mode,
        "source_size": list(src_size),
        "source_bytes": src.stat().st_size,
        "output": str(out.relative_to(ROOT)),
        "output_width": check.width,
        "output_height": check.height,
        "output_bytes": chosen_bytes,
        "output_kb": round(chosen_bytes / 1024.0, 2),
        "quality": chosen_q,
        "budget_bytes": BUDGET,
        "aspect_src": round(ratio_src, 6),
        "aspect_out": round(ratio_out, 6),
        "aspect_deviation_pct": round(ratio_dev_pct, 5),
        "luma_mean": round(float(luma.mean()), 3),
        "luma_std": round(float(luma.std()), 3),
        "checks": checks,
        "pass": bool(all(checks.values())),
    }
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    METRICS.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    return 0 if metrics["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
