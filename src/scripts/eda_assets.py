#!/usr/bin/env python3
"""Numerical CV audit of user/assets for Glitch Knight (Iteration 1A).

Strictly numeric inspection (no vision LLM). Produces:
  docs/reports/iter_1A_plots/assets_eda.json
  docs/reports/iter_1A_plots/assets_inspection_sheet.png

All measurements are deterministic and reproducible.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "user" / "assets"
OUT = ROOT / "docs" / "reports" / "iter_1A_plots"
OUT.mkdir(parents=True, exist_ok=True)

SNAKE_RE = re.compile(r"^[a-z0-9_.-]+$")
ALPHA_OPAQUE = 8            # threshold above which alpha counts as content
BG_DIFF_THRESHOLD = 18      # RGB distance to classify opaque pixel as content


def clean_name(name: str) -> str:
    """Propose a strict snake_case filename."""
    stem = Path(name).stem.lower()
    ext = Path(name).suffix.lower()
    stem = stem.replace("(", "_").replace(")", "_").replace(":", "_")
    stem = re.sub(r"[^a-z0-9]+", "_", stem)
    stem = re.sub(r"_+", "_", stem).strip("_")
    return f"{stem}{ext}"


def file_meta(p: Path) -> dict:
    return {
        "filename": p.name,
        "snake_case_valid": bool(SNAKE_RE.match(p.name)),
        "proposed_name": p.name if SNAKE_RE.match(p.name) else clean_name(p.name),
        "bytes": p.stat().st_size,
        "bytes_human": f"{p.stat().st_size / 1024 / 1024:.2f} MB",
    }


def get_alpha(img: Image.Image) -> np.ndarray | None:
    if "A" in img.getbands():
        return np.asarray(img.getchannel("A"), dtype=np.uint8)
    if "transparency" in img.info:
        try:
            return np.asarray(img.convert("RGBA").getchannel("A"), dtype=np.uint8)
        except Exception:
            return None
    return None


def corner_colors(rgb: np.ndarray) -> list[list[int]]:
    h, w = rgb.shape[:2]
    pts = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    return [[int(rgb[y, x, c]) for c in range(3)] for (x, y) in pts]


def content_mask(rgb: np.ndarray, alpha: np.ndarray | None) -> np.ndarray:
    """Boolean mask of visual content (handles genuine alpha or solid bg)."""
    if alpha is not None and int(alpha.min()) < 250:
        return alpha > ALPHA_OPAQUE
    corners = np.array(corner_colors(rgb), dtype=np.int16)
    bg = np.median(corners, axis=0)
    dist = np.sqrt(((rgb.astype(np.int16) - bg[None, None, :]) ** 2).sum(axis=2))
    return dist > BG_DIFF_THRESHOLD


def bbox_of(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.where(mask)
    if xs.size == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def analyze(p: Path) -> dict:
    rec = file_meta(p)
    with Image.open(p) as im:
        im.load()
        rec.update(
            format=im.format,
            mode=im.mode,
            width=im.width,
            height=im.height,
            megapixels=round(im.width * im.height / 1e6, 3),
            aspect_ratio=round(im.width / im.height, 4),
            aspect_label=aspect_label(im.width, im.height),
        )
        alpha = get_alpha(im)
        rgb = np.asarray(im.convert("RGB"), dtype=np.uint8)
        rgba = np.asarray(im.convert("RGBA"), dtype=np.uint8)

    h, w = rgb.shape[:2]
    rec["has_alpha_channel"] = alpha is not None
    if alpha is not None:
        a = alpha.astype(np.float32)
        rec["alpha"] = {
            "min": int(alpha.min()),
            "max": int(alpha.max()),
            "transparent_frac": round(float((a == 0).mean()), 5),
            "translucent_frac": round(float(((a > 0) & (a < 255)).mean()), 5),
            "opaque_frac": round(float((a == 255).mean()), 5),
            "has_real_transparency": bool((a < 250).mean() > 0.001),
        }
    else:
        rec["alpha"] = {
            "min": 255,
            "max": 255,
            "transparent_frac": 0.0,
            "translucent_frac": 0.0,
            "opaque_frac": 1.0,
            "has_real_transparency": False,
        }

    corners = corner_colors(rgb)
    corner_alpha = [int(alpha[y, x]) for (x, y) in
                    [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]] if alpha is not None else [255] * 4
    c_arr = np.array(corners, dtype=np.float32)
    rec["corners"] = {
        "rgb_tl_tr_bl_br": corners,
        "alpha_tl_tr_bl_br": corner_alpha,
        "uniform_solid_bg": bool(c_arr.std(axis=0).max() < 6.0),
        "corner_spread": round(float(c_arr.std(axis=0).max()), 3),
    }
    if alpha is not None and rec["alpha"]["transparent_frac"] < 0.001 and rec["corners"]["uniform_solid_bg"]:
        rec["background_verdict"] = "solid_opaque_bg_needs_cutout"
    elif alpha is not None and rec["alpha"]["transparent_frac"] >= 0.001:
        rec["background_verdict"] = "genuine_transparency"
    else:
        rec["background_verdict"] = "opaque_or_complex_bg"

    mask = content_mask(rgb, alpha)
    bb = bbox_of(mask)
    rec["content_pixels_frac"] = round(float(mask.mean()), 5)
    if bb is None:
        rec["bbox"] = None
        rec["geometry"] = None
        rec["luminance"] = luminance_stats(rgb, mask)
        return rec

    x0, y0, x1, y1 = bb
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    cx_canvas, cy_canvas = w / 2.0, h / 2.0
    cx_bbox, cy_bbox = (x0 + x1) / 2.0, (y0 + y1) / 2.0

    ys, xs = np.where(mask)
    weights = None
    if alpha is not None and rec["alpha"]["has_real_transparency"]:
        weights = alpha[ys, xs].astype(np.float64)
    cx_centroid = float(np.average(xs, weights=weights))
    cy_centroid = float(np.average(ys, weights=weights))

    rec["bbox"] = {
        "x0": x0, "y0": y0, "x1": x1, "y1": y1,
        "width": bw, "height": bh,
        "fill_frac_of_canvas": round(bw * bh / (w * h), 5),
    }
    rec["geometry"] = {
        "canvas_center": [round(cx_canvas, 2), round(cy_canvas, 2)],
        "bbox_center": [round(cx_bbox, 2), round(cy_bbox, 2)],
        "bbox_center_offset_px": [round(cx_bbox - cx_canvas, 2), round(cy_bbox - cy_canvas, 2)],
        "bbox_center_offset_norm": [
            round((cx_bbox - cx_canvas) / w, 5),
            round((cy_bbox - cy_canvas) / h, 5),
        ],
        "alpha_centroid": [round(cx_centroid, 2), round(cy_centroid, 2)],
        "centroid_offset_from_bbox_center_px": [
            round(cx_centroid - cx_bbox, 2),
            round(cy_centroid - cy_bbox, 2),
        ],
        "bbox_aspect_ratio": round(bw / bh, 4),
        "asymmetry_score": round(
            math.hypot(cx_centroid - cx_bbox, cy_centroid - cy_bbox) / max(bw, bh), 5
        ),
        "built_in_shadow_hint": bool(
            math.hypot(cx_centroid - cx_bbox, cy_centroid - cy_bbox) > 0.01 * max(bw, bh)
        ),
    }
    rec["luminance"] = luminance_stats(rgb, mask)
    return rec


def aspect_label(w: int, h: int) -> str:
    r = w / h
    common = [(4 / 3, "4:3"), (3 / 2, "3:2"), (16 / 9, "16:9"), (1.0, "1:1"), (3 / 4, "3:4")]
    for val, lbl in common:
        if abs(r - val) < 0.02:
            return lbl
    return f"{r:.3f}:1"


def luminance_stats(rgb: np.ndarray, mask: np.ndarray) -> dict:
    lum = (0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2])
    vals = lum[mask]
    if vals.size == 0:
        return {}
    return {
        "mean": round(float(vals.mean()), 2),
        "p05": round(float(np.percentile(vals, 5)), 2),
        "p95": round(float(np.percentile(vals, 95)), 2),
        "std": round(float(vals.std()), 2),
    }


def checkerboard(size: tuple[int, int], cell: int = 10,
                 c1=(210, 210, 210), c2=(150, 150, 150)) -> Image.Image:
    w, h = size
    board = Image.new("RGB", (w, h), c1)
    d = ImageDraw.Draw(board)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if ((x // cell) + (y // cell)) % 2:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=c2)
    return board


def load_font(size: int):
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def build_sheet(records: list[dict]) -> Path:
    cols = 4
    cell_w, cell_h = 360, 320
    rows = math.ceil(len(records) / cols)
    header_h = 70
    sheet = Image.new("RGB", (cols * cell_w, header_h + rows * cell_h), (28, 28, 32))
    draw = ImageDraw.Draw(sheet)
    f_title = load_font(22)
    f_name = load_font(13)
    f_small = load_font(11)

    draw.text((14, 12), "GLITCH KNIGHT - ASSETS INSPECTION SHEET (numerical CV audit)",
              font=f_title, fill=(235, 215, 160))
    draw.text((14, 44), f"assets: {len(records)}    red cross = bbox center    cyan cross = canvas center    checkerboard = alpha",
              font=f_small, fill=(200, 200, 200))

    for idx, rec in enumerate(records):
        r, c = divmod(idx, cols)
        ox, oy = c * cell_w, header_h + r * cell_h
        draw.rectangle([ox + 2, oy + 2, ox + cell_w - 2, oy + cell_h - 2],
                       outline=(70, 70, 80), width=1)
        thumb_max = (cell_w - 24, 200)
        with Image.open(ASSETS / rec["filename"]) as im:
            rgba = im.convert("RGBA")
            rgba.thumbnail(thumb_max, Image.LANCZOS)
            tw, th = rgba.size
            board = checkerboard((tw, th)).convert("RGBA")
            board.alpha_composite(rgba, (0, 0))
            px = ox + (cell_w - tw) // 2
            py = oy + 10
            sheet.paste(board.convert("RGB"), (px, py))

        if rec.get("bbox"):
            sx = tw / rec["width"]
            sy = th / rec["height"]
            bb = rec["bbox"]
            bcx = px + (bb["x0"] + bb["x1"]) / 2.0 * sx
            bcy = py + (bb["y0"] + bb["y1"]) / 2.0 * sy
            ccx = px + tw / 2.0
            ccy = py + th / 2.0
            arm = 9
            draw.line([bcx - arm, bcy, bcx + arm, bcy], fill=(255, 40, 40), width=2)
            draw.line([bcx, bcy - arm, bcx, bcy + arm], fill=(255, 40, 40), width=2)
            draw.line([ccx - arm, ccy, ccx + arm, ccy], fill=(0, 220, 230), width=2)
            draw.line([ccx, ccy - arm, ccx, ccy + arm], fill=(0, 220, 230), width=2)

        ty = oy + 216
        name_color = (235, 235, 235) if rec["snake_case_valid"] else (255, 120, 120)
        draw.text((ox + 10, ty), rec["filename"][:44], font=f_name, fill=name_color)
        geo = rec.get("geometry") or {}
        line2 = (f'{rec["width"]}x{rec["height"]}  {rec["mode"]}  {rec["bytes_human"]}')
        draw.text((ox + 10, ty + 18), line2, font=f_small, fill=(180, 200, 180))
        alpha = rec["alpha"]
        line3 = (f'alpha0={alpha["transparent_frac"]:.3f} '
                 f'half={alpha["translucent_frac"]:.3f}  {rec["background_verdict"][:30]}')
        draw.text((ox + 10, ty + 34), line3, font=f_small, fill=(190, 190, 210))
        if geo:
            off = geo["bbox_center_offset_px"]
            line4 = (f'bbox_off=({off[0]:+.1f},{off[1]:+.1f})px  '
                     f'asym={geo["asymmetry_score"]:.3f}')
            draw.text((ox + 10, ty + 50), line4, font=f_small, fill=(210, 200, 170))
        if not rec["snake_case_valid"]:
            draw.text((ox + 10, ty + 66), f'-> {rec["proposed_name"]}', font=f_small,
                      fill=(255, 160, 80))

    path = OUT / "assets_inspection_sheet.png"
    sheet.save(path)
    return path


def build_comparison(records: list[dict]) -> dict:
    by_name = {r["filename"]: r for r in records}

    def pick(names):
        return [by_name[n] for n in names if n in by_name]

    def brief(r):
        geo = r.get("geometry") or {}
        return {
            "filename": r["filename"],
            "size": [r["width"], r["height"]],
            "mode": r["mode"],
            "background_verdict": r["background_verdict"],
            "transparent_frac": r["alpha"]["transparent_frac"],
            "bbox": r.get("bbox"),
            "bbox_center_offset_px": geo.get("bbox_center_offset_px"),
            "asymmetry_score": geo.get("asymmetry_score"),
        }

    knobs = pick(["knob_black.png", "knob_white.png"])
    switch = pick(["sw_up.png", "sw_center.png", "sw_down.png"])
    bodies = pick(["bg_gk_v1.png", "bg_gk_v2.png", "full_pedal_gk.png", "concept_gk.jpg"])

    switch_centers = {}
    for r in switch:
        geo = r.get("geometry") or {}
        switch_centers[r["filename"]] = geo.get("alpha_centroid")

    return {
        "body_candidates": [brief(r) for r in bodies],
        "knob_candidates": [brief(r) for r in knobs],
        "switch_candidates": [brief(r) for r in switch],
        "switch_alpha_centroids": switch_centers,
        "dirty_names": [
            {"filename": r["filename"], "proposed_name": r["proposed_name"]}
            for r in records if not r["snake_case_valid"]
        ],
    }


def main() -> None:
    files = sorted([p for p in ASSETS.iterdir() if p.is_file()])
    records = []
    for p in files:
        try:
            records.append(analyze(p))
        except Exception as exc:  # keep the audit going
            records.append({**file_meta(p), "error": repr(exc)})
    sheet = build_sheet(records)
    payload = {
        "generated_by": "src/scripts/eda_assets.py",
        "assets_dir": str(ASSETS),
        "count": len(records),
        "sheet": str(sheet.relative_to(ROOT)),
        "records": records,
        "comparison": build_comparison(records),
    }
    out_json = OUT / "assets_eda.json"
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    print(json.dumps({
        "assets": len(records),
        "sheet": str(sheet),
        "json": str(out_json),
        "dirty_names": payload["comparison"]["dirty_names"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
