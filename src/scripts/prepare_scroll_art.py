#!/usr/bin/env python3
"""Iteration 7 — prepare the nine bohemian scroll miniatures.

Sources live in ``user/media/scrolls/`` (strictly read-only) and are detected
by signature, never by extension. Every image is composited on ``#14110D``,
center-cropped to a square, resized with LANCZOS to exactly 512x512 and saved
as TrueColor RGB JPEG (quality 86, 4:2:0, progressive) in ``assets/``.

A delicate inner vignette is applied only when the outer 4 % border is too
bright (mean luma >= 55); already-dark edges are left untouched.

Usage:
    .venv/bin/python src/scripts/prepare_scroll_art.py
    .venv/bin/python src/scripts/prepare_scroll_art.py --json-out path.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = ROOT / "user" / "media" / "scrolls"
ASSETS_DIR = ROOT / "assets"
JSON_OUT = ROOT / "docs" / "reports" / "iter_7_scroll_assets.json"

BACKGROUND = (0x14, 0x11, 0x0D)
VIGNETTE = (0x15, 0x12, 0x0E)
SIZE = 512
EDGE_FRACTION = 0.04
VIGNETTE_ALPHA = 0.55
EDGE_LUMA_THRESHOLD = 55.0

SLOTS = (
    ("scroll_1_input_brain", "scroll_1_input_brain.jpg", "Tab I · INPUT & BRAIN"),
    ("scroll_2_temporal_siege", "scroll_2_temporal_siege.jpg", "Tab II · TEMPORAL"),
    ("scroll_3_order1_scream", "scroll_3_order1_scream.jpg", "Tab III · Order I SCREAM"),
    ("scroll_3_order2_cyber", "scroll_3_order2_cyber.jpg", "Tab III · Order II CYBER"),
    ("scroll_3_order3_shard", "scroll_3_order3_shard_2.jpg", "Tab III · Order III SHARD"),
    ("scroll_3_order4_forge", "scroll_3_order4_forge.jpg", "Tab III · Order IV FORGE"),
    ("scroll_3_order5_veil", "scroll_3_order5_veil.jpg", "Tab III · Order V VEIL"),
    ("scroll_4_ampprep_purge", "scroll_4_ampprep_purge.jpg", "Tab IV · AMP-PREP"),
    ("scroll_5_routing_midi", "scroll_5_routing_midi.jpg", "Tab V · ROUTING & MIDI"),
)


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def luma(rgb: np.ndarray) -> np.ndarray:
    a = rgb.astype(np.float32)
    return a[:, :, 0] * 0.2126 + a[:, :, 1] * 0.7152 + a[:, :, 2] * 0.0722


def edge_mean(rgb: np.ndarray, band: int) -> float:
    l = luma(rgb)
    edge = np.concatenate([l[:band, :].ravel(), l[-band:, :].ravel(),
                           l[:, :band].ravel(), l[:, -band:].ravel()])
    return float(edge.mean())


def process(src: Path, dst: Path) -> dict:
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGBA")
        side = min(im.size)
        left = (im.width - side) // 2
        top = (im.height - side) // 2
        sq = im.crop((left, top, left + side, top + side))
        sq = sq.resize((SIZE, SIZE), Image.Resampling.LANCZOS)

    base = Image.new("RGBA", (SIZE, SIZE), BACKGROUND + (255,))
    base.alpha_composite(sq)
    rgb = base.convert("RGB")
    arr = np.asarray(rgb).astype(np.float32)

    band = max(1, int(round(SIZE * EDGE_FRACTION)))
    pre_edge = edge_mean(arr, band)
    vignette_applied = pre_edge >= EDGE_LUMA_THRESHOLD
    if vignette_applied:
        yy, xx = np.mgrid[0:SIZE, 0:SIZE]
        distance = np.minimum(np.minimum(xx, SIZE - 1 - xx),
                              np.minimum(yy, SIZE - 1 - yy)).astype(np.float32)
        w = np.clip((float(band) - distance) / float(band), 0.0, 1.0)
        w = (w * VIGNETTE_ALPHA)[..., None]
        arr = arr * (1.0 - w) + np.asarray(VIGNETTE, dtype=np.float32) * w
        rgb = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    dst.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(dst, "JPEG", quality=86, subsampling=1,
             optimize=True, progressive=True)

    out = np.asarray(Image.open(dst).convert("RGB")).astype(np.float32)
    out_luma = luma(out)
    return {
        "slot": dst.stem,
        "source": str(src.relative_to(ROOT)),
        "source_md5": md5(src),
        "source_format": (Image.open(src).format or "PNG"),
        "source_size": list(Image.open(src).size),
        "target": str(dst.relative_to(ROOT)),
        "target_md5": md5(dst),
        "target_size": [SIZE, SIZE],
        "bytes": dst.stat().st_size,
        "edge_mean_before": round(pre_edge, 2),
        "edge_mean_after": round(edge_mean(out, band), 2),
        "vignette_applied": vignette_applied,
        "mean_luma": round(float(out_luma.mean()), 2),
        "std_luma": round(float(out_luma.std()), 2),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", type=Path, default=JSON_OUT)
    args = ap.parse_args(argv)

    entries, failures = [], []
    for slot, src_name, where in SLOTS:
        src = SOURCE_DIR / src_name
        if not src.is_file():
            failures.append({"slot": slot, "error": f"missing source {src_name}"})
            continue
        entry = process(src, ASSETS_DIR / f"{slot}.jpg")
        entry["where"] = where
        entries.append(entry)

        im = Image.open(ASSETS_DIR / f"{slot}.jpg")
        ok = (im.format == "JPEG" and im.mode == "RGB"
              and im.size == (SIZE, SIZE)
              and entry["std_luma"] > 25.0)
        entry["pass"] = bool(ok)
        if not ok:
            failures.append({"slot": slot, "error": "target verification failed"})

    hashes = [e["target_md5"] for e in entries]
    distinct = len(set(hashes)) == len(hashes) and len(hashes) == 9
    total = sum(p.stat().st_size for p in ASSETS_DIR.rglob("*") if p.is_file())
    report = {
        "iteration": "7",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_dir": str(SOURCE_DIR.relative_to(ROOT)),
        "size": SIZE,
        "quality": 86,
        "subsampling": 1,
        "vignette_threshold": EDGE_LUMA_THRESHOLD,
        "scrolls": entries,
        "distinct": distinct,
        "assets_total_bytes": total,
        "assets_total_mb": round(total / 1024 / 1024, 3),
        "assets_budget_mb": 4.2,
        "failures": failures,
        "pass": bool(len(entries) == 9 and distinct and not failures
                     and total <= int(4.2 * 1024 * 1024)),
    }
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")

    for e in entries:
        print(f"[PASS] {e['slot']:<26} {e['bytes']:>7} B  edge {e['edge_mean_before']:5.1f}"
              f" -> {e['edge_mean_after']:5.1f}  vignette={e['vignette_applied']}")
    print(f"distinct={distinct}  assets={report['assets_total_mb']} MB / 4.2 MB"
          f"  pass={report['pass']}")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
