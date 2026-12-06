#!/usr/bin/env python3
"""Iteration 4A asset calibration (Phase A, no production C++).

Reads strictly from ``user/assets/`` and writes cleaned, calibrated sprites to
``assets/`` plus the machine-readable layout contract ``assets/layout.json``.

All inspection is numeric (Pillow / numpy / scipy).  No vision model is used.

Pipeline
--------
1. backdrop_4x3.jpg    : user/assets/background_v1(4:3).jpg -> 1440x1080 JPEG
2. pedal_body.png      : user/assets/bg_gk_v2.png -> alpha normalisation, tight
                         silhouette crop, 1160 px tall, baked control recesses kept
3. knob_white.png      : baked shadow removed, optical washer centre, 512x512
4. knob_black.png      : optical washer centre, 512x512
5. sw_base/lever_up/lever_center/lever_down : 2x2 sheet -> separate metal
   base + three top-lit levers, shared lever scale, hinges at (128,128)
6. fs_base/fs_button   : unified scale, centre at (128,128), 256x256
7. layout.json         : CV-measured control anchors + snapped symmetry contract

Deterministic: RANSAC uses a fixed numpy Generator seed.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "user" / "assets"
SRC_MEDIA = ROOT / "user" / "media"
OUT = ROOT / "assets"
REPORTS = ROOT / "docs" / "reports" / "iter_4A_plots"
OUT.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

FULL = SRC / "full_pedal_gk.png"
BODY = SRC / "bg_gk_v2.png"

# Output geometry contract -------------------------------------------------
BODY_OUT_H = 1160          # 1100..1200 target
KNOB_OUT = 512
KNOB_COVER = 0.90          # knob body diameter = 90 % of the 512 canvas
SW_OUT = 256
SW_BEZEL_R_OUT = 78.0      # bezel radius on the 256 switch canvas
FS_OUT = 256
FS_BASE_R_OUT = 116.0      # base washer radius on the 256 footswitch canvas
FS_BUTTON_COVER = 0.90     # button cap diameter = 90 % of the 256 canvas
FS_VISUAL_SAFETY = 1.05    # 4C: cap visual = reference ratio * 1.05 (~0.662)
HL_CAP = 228               # soft metal highlight ceiling (>240 -> 228)


# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------
def load_rgba(path: Path) -> Image.Image:
    return Image.open(path).convert("RGBA")


def arr(img: Image.Image) -> np.ndarray:
    return np.asarray(img, dtype=np.float64)


def to_img(a: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def content_bbox(alpha: np.ndarray, th: float = 8.0):
    ys, xs = np.nonzero(alpha > th)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def ransac_circle(points: np.ndarray, *, iters: int = 3000, thr: float = 2.0,
                  rmin: float = 8.0, rmax: float = 4000.0, seed: int = 12345):
    """Deterministic RANSAC circle fit; returns (cx, cy, r, inliers, n)."""
    rng = np.random.default_rng(seed)
    best = None
    best_inl = 0
    pts = np.asarray(points, dtype=np.float64)
    n = len(pts)
    for _ in range(iters):
        p = pts[rng.choice(n, 3, replace=False)]
        (ax, ay), (bx, by), (cx, cy) = p
        d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
        if abs(d) < 1e-9:
            continue
        ux = ((ax * ax + ay * ay) * (by - cy)
              + (bx * bx + by * by) * (cy - ay)
              + (cx * cx + cy * cy) * (ay - by)) / d
        uy = ((ax * ax + ay * ay) * (cx - bx)
              + (bx * bx + by * by) * (ax - cx)
              + (cx * cx + cy * cy) * (bx - ax)) / d
        r = math.hypot(ax - ux, ay - uy)
        if not (rmin < r < rmax):
            continue
        dist = np.abs(np.hypot(pts[:, 0] - ux, pts[:, 1] - uy) - r)
        inl = int((dist < thr).sum())
        if inl > best_inl:
            best_inl = inl
            best = (float(ux), float(uy), float(r))
    if best is None:
        raise RuntimeError("RANSAC failed to find a circle")
    return (*best, best_inl, n)


def boundary_of(mask: np.ndarray, iterations: int = 1) -> np.ndarray:
    return mask & ~ndi.binary_erosion(mask, iterations=iterations)


def largest_component(mask: np.ndarray):
    lab, n = ndi.label(mask)
    if n == 0:
        return None
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    k = int(np.argmax(sizes)) + 1
    return lab == k


def circle_fit_mask(mask: np.ndarray, **kw):
    m = ndi.binary_fill_holes(largest_component(mask))
    bd = boundary_of(m, 2)
    ys, xs = np.nonzero(bd)
    cx, cy, r, inl, n = ransac_circle(np.c_[xs, ys], **kw)
    return cx, cy, r, inl, n, m


def compress_highlights(rgb: np.ndarray, cap: float = HL_CAP, knee: float = 238.0):
    """Softly compress specular highlights above ``knee`` down to ``cap``."""
    out = rgb.copy()
    hi = rgb > knee
    if hi.any():
        span = 255.0 - knee
        t = (rgb[hi] - knee) / span
        out[hi] = knee + (cap - knee) * np.sqrt(np.clip(t, 0, 1))
    return out


# ---------------------------------------------------------------------------
# 1. backdrop
# ---------------------------------------------------------------------------
def build_icons():
    """Recolour the Volante undo/redo glyphs to the top-bar parchment gold.

    Source priority:
      1. sibling project ``../vst_volante/assets/arrow_{undo,redo}.png``
      2. ``user/assets/arrow_{undo,redo}.png`` (if the artist drops them there)
    If neither is present the committed ``assets/icon_*.png`` are kept.
    """
    target = "#E8D5AA"
    out = {}
    for name in ("undo", "redo"):
        cands = [
            ROOT.parent / "vst_volante" / "assets" / f"arrow_{name}.png",
            SRC / f"arrow_{name}.png",
        ]
        src = next((p for p in cands if p.exists()), None)
        dst = OUT / f"icon_{name}.png"
        if src is None:
            out[name] = {"source": None, "file": dst.name if dst.exists() else None,
                         "bytes": dst.stat().st_size if dst.exists() else 0}
            continue
        a = arr(Image.open(src).convert("RGBA"))
        rgb = np.array([int(target[i:i + 2], 16) for i in (1, 3, 5)],
                       dtype=np.float64)
        a[..., :3] = rgb[None, None, :]
        im = to_img(a)
        im.save(dst, optimize=True)
        ys, xs = np.nonzero(a[..., 3] > 8)
        out[name] = {
            "source": str(src.relative_to(ROOT.parent)) if src.is_relative_to(ROOT.parent)
                      else str(src),
            "file": dst.name,
            "size": list(im.size),
            "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
            "color": target,
            "bytes": dst.stat().st_size,
        }
    return out


def build_lock_icons():
    """4x supersampled padlock glyphs (closed / open) in parchment gold."""
    ss = 4
    size = 256
    W = size * ss
    colour = (232, 213, 170, 255)
    stroke = 62  # 15.5 px at 256

    def render(open_lock: bool):
        im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        body_w, body_h = 330, 250
        cx = W // 2
        body_top = 500
        body = [cx - body_w // 2, body_top, cx + body_w // 2, body_top + body_h]
        r = 70
        d.rounded_rectangle(body, radius=r, fill=colour)

        # Keyhole (punched out so the bar/plate shows through).
        hole = [cx - 34, body_top + 76, cx + 34, body_top + 156]
        d.ellipse(hole, fill=(0, 0, 0, 0))
        d.rectangle([cx - 16, body_top + 140, cx + 16, body_top + 205],
                    fill=(0, 0, 0, 0))

        # Shackle
        sh_r = 120
        sh_cy = body_top + 10
        box = [cx - sh_r, sh_cy - sh_r, cx + sh_r, sh_cy + sh_r]
        if open_lock:
            # Hinged open: arc lifted and rotated, with a clear right-hand gap.
            d.arc([box[0] + 92, box[1] - 78, box[2] + 92, box[3] - 78],
                  190, 330, fill=colour, width=stroke)
            d.line([box[0] + 92 + 2, sh_cy + 6, box[0] + 92 + 2, body_top - 22],
                   fill=colour, width=stroke)
        else:
            d.arc(box, 180, 360, fill=colour, width=stroke)
            d.line([box[0] + stroke // 2, sh_cy, box[0] + stroke // 2, body_top + 4],
                   fill=colour, width=stroke)
            d.line([box[2] - stroke // 2, sh_cy, box[2] - stroke // 2, body_top + 4],
                   fill=colour, width=stroke)
        return im.resize((size, size), Image.Resampling.LANCZOS)

    meta = {}
    for name, is_open in (("icon_lock_closed.png", False), ("icon_lock_open.png", True)):
        img = render(is_open)
        img.save(OUT / name, optimize=True)
        meta[name] = {"bytes": (OUT / name).stat().st_size,
                      "size": [size, size], "color": "#E8D5AA"}
    return meta


def build_about_banner():
    """620x170 horizontal banner from user/media, numerically cropped."""
    src = SRC_MEDIA / "hero_banner.jpg"
    if not src.exists():
        src = SRC_MEDIA / "pedal_showcase.jpg"
    im = Image.open(src).convert("RGB")
    w, h = im.size
    target_ar = 620.0 / 170.0
    # Work on a downscaled copy to keep the window search cheap.
    small = im.resize((max(1, w // 8), max(1, h // 8)), Image.Resampling.LANCZOS)
    sw, sh = small.size
    cw = int(min(sw, sh * target_ar))
    ch = int(round(cw / target_ar))
    if ch > sh:
        ch = sh
        cw = int(round(ch * target_ar))
    a = np.asarray(small, dtype=np.float64).mean(axis=2)
    best, bx, by = -1.0, (sw - cw) // 2, (sh - ch) // 2
    for yy in range(0, max(1, sh - ch + 1), max(1, ch // 6)):
        for xx in range(0, max(1, sw - cw + 1), max(1, cw // 8)):
            win = a[yy:yy + ch, xx:xx + cw]
            score = float(win.std()) + 0.25 * float(np.abs(np.diff(win, axis=1)).mean())
            if score > best:
                best, bx, by = score, xx, yy
    left = int(bx * w / sw)
    top = int(by * h / sh)
    right = left + int(cw * w / sw)
    bottom = top + int(ch * h / sh)
    out = im.crop((left, top, right, bottom)).resize((620, 170), Image.Resampling.LANCZOS)
    out.save(OUT / "about_banner.jpg", quality=86, optimize=True, progressive=True)
    return {"file": "about_banner.jpg", "size": [620, 170],
            "bytes": (OUT / "about_banner.jpg").stat().st_size,
            "source": str(src.relative_to(ROOT)),
            "crop": [left, top, right, bottom]}


def build_backdrop():
    im = Image.open(SRC / "background_v1(4:3).jpg").convert("RGB")
    im = im.resize((1440, 1080), Image.Resampling.LANCZOS)
    a = np.asarray(im, dtype=np.float64)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx - (w - 1) / 2.0) / ((w - 1) / 2.0)
    ny = (yy - (h - 1) / 2.0) / ((h - 1) / 2.0)
    r2 = np.clip((nx * nx + ny * ny) / 2.0, 0, 1)
    vig = 1.0 - 0.20 * (r2 ** 1.35)
    a *= vig[:, :, None]
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    path = OUT / "backdrop_4x3.jpg"
    out.save(path, quality=89, optimize=True, progressive=True)
    return {"file": path.name, "size": [1440, 1080], "bytes": path.stat().st_size,
            "vignette_strength": 0.20}


# ---------------------------------------------------------------------------
# 2. pedal body + control recess detection
# ---------------------------------------------------------------------------
def detect_recesses(bg_rgb: np.ndarray, alpha: np.ndarray):
    """Pure-black recess discs baked into bg_gk_v2 (mounting points)."""
    black = (bg_rgb.max(axis=2) < 14) & (alpha > 200)
    black = ndi.binary_closing(ndi.binary_opening(black, iterations=1), iterations=2)
    lab, n = ndi.label(black)
    out = []
    for i in range(1, n + 1):
        m = lab == i
        area = int(m.sum())
        if area < 250:
            continue
        ys, xs = np.nonzero(m)
        w = xs.max() - xs.min() + 1
        h = ys.max() - ys.min() + 1
        out.append({
            "cx": float(xs.mean()), "cy": float(ys.mean()),
            "w": int(w), "h": int(h), "area": area,
            "fill": area / float(w * h),
            "r_eq": math.sqrt(area / math.pi),
        })
    out.sort(key=lambda d: d["area"], reverse=True)
    return out


def detect_concept_knobs(full_rgb: np.ndarray):
    """Bright white knobs on full_pedal_gk; RANSAC circle on each blob."""
    lum = full_rgb.mean(axis=2)
    band = np.zeros_like(lum, dtype=bool)
    band[300:540, 150:1080] = True
    m = (lum > 170) & band
    lab, n = ndi.label(m)
    sizes = ndi.sum(m, lab, range(1, n + 1))
    idx = np.argsort(sizes)[::-1][:5]
    knobs = []
    for k in idx:
        comp = lab == (k + 1)
        cx, cy, r, inl, tot = circle_fit_mask(comp, rmin=35, rmax=80, thr=1.5,
                                              seed=int(k) + 11)[:5]
        knobs.append({"cx": round(cx, 2), "cy": round(cy, 2), "r": round(r, 2),
                      "inliers": inl, "points": tot})
    knobs.sort(key=lambda d: d["cx"])
    return knobs


def detect_order_clusters(bg_rgb: np.ndarray, center, rmin=50.0, rmax=115.0):
    """Yellow roman-numeral clusters around the ORDER recess (bg_gk_v2).

    Angle convention: 12 o'clock = 0 deg, clockwise positive (-180..180).
    """
    R, G, B = bg_rgb[..., 0], bg_rgb[..., 1], bg_rgb[..., 2]
    cx, cy = center
    yy, xx = np.mgrid[0:bg_rgb.shape[0], 0:bg_rgb.shape[1]]
    d = np.hypot(xx - cx, yy - cy)
    yellow = ((R > 140) & (G > 100) & (B < 95)
              & (R > G + 22) & (G > B + 25)
              & (d >= rmin) & (d <= rmax))
    m = ndi.binary_closing(ndi.binary_opening(yellow, iterations=1),
                           structure=np.ones((3, 3)), iterations=3)
    lab, n = ndi.label(m)
    sizes = ndi.sum(m, lab, range(1, n + 1))
    out = []
    for i in range(1, n + 1):
        area = int(sizes[i - 1])
        if area < 25:
            continue
        ys, xs = np.nonzero(lab == i)
        mx, my = float(xs.mean()), float(ys.mean())
        ang = math.degrees(math.atan2(mx - cx, -(my - cy)))
        out.append({
            "area": area,
            "cx": round(mx, 3), "cy": round(my, 3),
            "angle_deg": round(ang, 2),
            "radius_src": round(math.hypot(mx - cx, my - cy), 3),
            "bbox_w": int(xs.max() - xs.min() + 1),
            "bbox_h": int(ys.max() - ys.min() + 1),
        })
    out.sort(key=lambda c: c["angle_deg"])
    for i, c in enumerate(out):
        c["angle_index"] = i
    return out



def build_body(bg_rgba: Image.Image):
    PAD = 16
    a = arr(bg_rgba)
    alpha = a[:, :, 3]
    # alpha normalisation: the file uses a 253 max, lift to 255 preserving AA.
    a[:, :, 3] = np.clip(alpha * (255.0 / 253.0), 0, 255)
    alpha_n = a[:, :, 3]
    x0, y0, x1, y1 = content_bbox(alpha_n, 8)
    ch, cw = y1 - y0 + 1, x1 - x0 + 1
    # transparent 16 px pad so the silhouette edge resamples cleanly
    padded = np.zeros((ch + 2 * PAD, cw + 2 * PAD, 4), dtype=np.float64)
    padded[PAD:PAD + ch, PAD:PAD + cw] = a[y0:y1 + 1, x0:x1 + 1]
    im = to_img(padded)
    new_w = int(round(BODY_OUT_H * padded.shape[1] / padded.shape[0]))
    im = im.resize((new_w, BODY_OUT_H), Image.Resampling.LANCZOS)
    path = OUT / "pedal_body.png"
    im.save(path, optimize=True)
    return {
        "file": path.name,
        "src_bbox": [int(x0), int(y0), int(cw), int(ch)],
        "pad_src": PAD,
        "crop_bbox": [int(x0 - PAD), int(y0 - PAD),
                      int(cw + 2 * PAD), int(ch + 2 * PAD)],
        "out_size": [int(new_w), int(BODY_OUT_H)],
        "out_scale": BODY_OUT_H / float(ch + 2 * PAD),
        "bytes": path.stat().st_size,
        "alpha_max_src": 253,
        "alpha_normalised_to": 255,
    }


# ---------------------------------------------------------------------------
# 3/4. knobs
# ---------------------------------------------------------------------------
def build_knob(path_in: Path, path_out: Path, *, remove_shadow: bool):
    im = load_rgba(path_in)
    a = arr(im)
    alpha = a[:, :, 3]
    cx, cy, r, inl, n, _ = circle_fit_mask(alpha > 200, rmin=200, rmax=1600,
                                           thr=2.0, seed=7)
    if remove_shadow:
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        dist = np.hypot(xx - cx, yy - cy)
        ramp = np.clip((r + 1.0 - dist) / 2.0, 0.0, 1.0)
        a[:, :, 3] *= ramp
        a[:, :, :3] = compress_highlights(a[:, :, :3])
    # crop square so the disc diameter is KNOB_COVER * KNOB_OUT
    side = int(round(2.0 * r / KNOB_COVER))
    half = side / 2.0
    bx0 = int(round(cx - half))
    by0 = int(round(cy - half))
    canvas = np.zeros((side, side, 4), dtype=np.float64)
    sx0, sy0 = max(0, bx0), max(0, by0)
    sx1, sy1 = min(a.shape[1], bx0 + side), min(a.shape[0], by0 + side)
    canvas[sy0 - by0:sy1 - by0, sx0 - bx0:sx1 - bx0] = a[sy0:sy1, sx0:sx1]
    out = to_img(canvas).resize((KNOB_OUT, KNOB_OUT), Image.Resampling.LANCZOS)
    out.save(path_out, optimize=True)
    ox, oy = KNOB_OUT / 2.0, KNOB_OUT / 2.0
    return {
        "file": path_out.name,
        "source": path_in.name,
        "optical_center_src": [round(cx, 3), round(cy, 3)],
        "radius_src": round(r, 3),
        "crop_side_src": side,
        "body_diameter_out": round(KNOB_COVER * KNOB_OUT, 2),
        "bytes": path_out.stat().st_size,
        "shadow_removed": bool(remove_shadow),
        "optical_center_out": [ox, oy],
    }


def wobble_test(img: Image.Image, center=(256.0, 256.0), angles=(0, 90, 180, 270)):
    """Rotate around the canvas centre, measure centroid + radius drift."""
    cx, cy = center
    rec = []
    for ang in angles:
        rot = img.rotate(ang, resample=Image.Resampling.BICUBIC,
                         center=(cx, cy))
        a = arr(rot)[:, :, 3]
        m = a > 200
        if m.sum() < 100:
            rec.append({"angle": ang, "cx": cx, "cy": cy, "r": 0.0})
            continue
        ys, xs = np.nonzero(m)
        ox, oy = float(xs.mean()), float(ys.mean())
        rr = math.sqrt(m.sum() / math.pi)
        rec.append({"angle": ang, "cx": ox, "cy": oy, "r": rr})
    cxs = np.array([r["cx"] for r in rec])
    cys = np.array([r["cy"] for r in rec])
    rs = np.array([r["r"] for r in rec])
    drift = float(np.max(np.hypot(cxs - cxs.mean(), cys - cys.mean())))
    return {
        "angles": rec,
        "centroid_drift_px": round(drift, 4),
        "radius_spread_px": round(float(rs.max() - rs.min()), 4),
        "pass": bool(drift < 1.0 and (rs.max() - rs.min()) < 1.0),
    }


# ---------------------------------------------------------------------------
# 5. 3-way switch — 2x2 sheet -> base + three separately lit levers
# ---------------------------------------------------------------------------
SW_SHEET_STEMS = ("sw_toggle_sheet",)
SW_LEGACY = ("sw_center.png", "sw_down.png", "sw_up.png")
SW_QUADRANTS = {
    "base":   (0, 0, 0.5, 0.5),
    "up":     (0.5, 0, 1.0, 0.5),
    "center": (0, 0.5, 0.5, 1.0),
    "down":   (0.5, 0.5, 1.0, 1.0),
}
SW_PIVOT = (SW_OUT / 2.0, SW_OUT / 2.0)
SW_MARGIN = 12.0
SW_DOWN_RELIGHT = 0.12      # vertical gain: +12 % top, -12 % bottom


def _find_sheet() -> Path:
    for stem in SW_SHEET_STEMS:
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            p = SRC / f"{stem}{ext}"
            if p.exists():
                return p
    raise FileNotFoundError("user/assets/sw_toggle_sheet.(png|jpg|webp) missing")


def _segment_white_bg(rgb: np.ndarray, thr: float = 30.0) -> np.ndarray:
    """Border flood-fill segmentation that never punches highlights.

    Only the white background connected to a quadrant border becomes
    transparent; every enclosed region (a white specular highlight on the
    chrome) is preserved by ``binary_fill_holes``.
    """
    dist = np.linalg.norm(rgb - 255.0, axis=2)
    bg = dist < thr
    lab, _ = ndi.label(bg)
    border = set(lab[0, :]) | set(lab[-1, :]) \
        | set(lab[:, 0]) | set(lab[:, -1])
    border.discard(0)
    fg = ~np.isin(lab, list(border))
    fg = ndi.binary_fill_holes(fg)
    return largest_component(fg)


def _inpaint_rgb(rgb: np.ndarray, fg: np.ndarray) -> np.ndarray:
    """Nearest-object-colour fill outside the silhouette.

    Prevents the white background from bleeding into the soft edge when the
    sprite is re-sampled (otherwise a light 1-px fringe appears around chrome).
    """
    idx = ndi.distance_transform_edt(~fg, return_distances=False,
                                     return_indices=True)
    return rgb[tuple(idx)]


def _soft_alpha(fg: np.ndarray, erode: int = 1, blur: float = 0.6) -> np.ndarray:
    core = ndi.binary_erosion(fg, iterations=erode)
    a = ndi.gaussian_filter(core.astype(np.float64), blur)
    return np.clip(a, 0.0, 1.0)


def _well_center(rgb: np.ndarray, fg: np.ndarray):
    lum = rgb.mean(axis=2)
    ys, xs = np.nonzero(fg)
    cx0, cy0 = xs.mean(), ys.mean()
    yy, xx = np.mgrid[0:rgb.shape[0], 0:rgb.shape[1]]
    rr = np.hypot(xx - cx0, yy - cy0)
    m = (lum < 55.0) & (rr < 200.0)
    return float(xx[m].mean()), float(yy[m].mean())


def _outer_radius(fg: np.ndarray, center) -> float:
    bd = boundary_of(fg, 1)
    ys, xs = np.nonzero(bd)
    d = np.hypot(xs - center[0], ys - center[1])
    return float(np.percentile(d, 99.5))


def _cap_pivot(fg: np.ndarray, side: str):
    """Pivot = centre of the rounded neck cap.

    The neck and the shaft share the same thickness, so a raw distance-transform
    ridge is ambiguous along the shaft.  Instead the cap radius is measured from
    the widest row inside the outermost 15 % of the silhouette and the pivot is
    placed one radius inwards from that edge.
    """
    dt = ndi.distance_transform_edt(fg)
    ys, xs = np.nonzero(fg)
    top, bot = int(ys.min()), int(ys.max())
    if side == "center":
        iy, ix = np.unravel_index(int(np.argmax(dt)), dt.shape)
        return float(ix), float(iy)
    h = bot - top + 1
    span = max(40, int(0.15 * h))
    if side == "bottom":
        lo, hi = bot - span, bot
    else:
        lo, hi = top, top + span
    widths = []
    for y in range(lo, hi + 1):
        row = np.nonzero(fg[y])[0]
        widths.append(int(row.max() - row.min() + 1) if row.size else 0)
    r_neck = max(widths) / 2.0
    py = (bot - r_neck) if side == "bottom" else (top + r_neck)
    y0 = int(round(py - r_neck))
    y1 = int(round(py + r_neck))
    yy, xx = np.mgrid[0:fg.shape[0], 0:fg.shape[1]]
    m = fg & (yy >= max(0, y0)) & (yy <= min(fg.shape[0] - 1, y1))
    return float(xx[m].mean()), float(py)


def _affine_pivot(rgb: np.ndarray, alpha: np.ndarray, pivot, scale,
                  out: int = SW_OUT) -> Image.Image:
    coeffs = (1.0 / scale, 0.0, pivot[0] - (out / 2.0) / scale,
              0.0, 1.0 / scale, pivot[1] - (out / 2.0) / scale)
    rgb_img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    a_img = Image.fromarray(np.clip(alpha * 255.0, 0, 255).astype(np.uint8), "L")
    rgb_img = rgb_img.transform((out, out), Image.Transform.AFFINE, coeffs,
                                resample=Image.Resampling.BICUBIC)
    a_img = a_img.transform((out, out), Image.Transform.AFFINE, coeffs,
                            resample=Image.Resampling.BICUBIC)
    return Image.fromarray(
        np.dstack([np.asarray(rgb_img), np.asarray(a_img)]), "RGBA")


def _relight_top(rgb: np.ndarray, fg: np.ndarray, gain: float) -> np.ndarray:
    """Gentle vertical re-light so the top half reads brighter than the
    bottom half (source BR quadrant was rendered with inverted vertical
    shading, unlike the other three quadrants)."""
    ys = np.nonzero(fg)[0]
    y0, y1 = int(ys.min()), int(ys.max())
    yy = np.arange(rgb.shape[0], dtype=np.float64)
    t = np.clip((yy - y0) / max(1.0, float(y1 - y0)), 0.0, 1.0)
    g = 1.0 + gain * (1.0 - 2.0 * t)
    return np.clip(rgb * g[:, None, None], 0.0, 255.0)


def _fit_circle(xs: np.ndarray, ys: np.ndarray):
    a = np.c_[2.0 * xs, 2.0 * ys, np.ones_like(xs)]
    b = xs * xs + ys * ys
    cx, cy, c = np.linalg.lstsq(a, b, rcond=None)[0]
    return float(cx), float(cy), float(np.sqrt(c + cx * cx + cy * cy))


def _bezel_center(fg: np.ndarray):
    bd = boundary_of(fg, 1)
    ys, xs = np.nonzero(bd)
    rough = (xs.mean(), ys.mean())
    d = np.hypot(xs - rough[0], ys - rough[1])
    m = d > 0.85 * np.percentile(d, 99.5)
    return _fit_circle(xs[m].astype(np.float64), ys[m].astype(np.float64))


def _cap_center_fit(alpha: np.ndarray, side: str):
    """Fit the bottom/top rounded cap arc; returns the mechanical pivot."""
    fg = alpha > 8.0
    bd = boundary_of(fg, 1)
    ys, xs = np.nonzero(fg)
    top, bot = int(ys.min()), int(ys.max())
    if side == "center":
        dt = ndi.distance_transform_edt(fg)
        iy, ix = np.unravel_index(int(np.argmax(dt)), dt.shape)
        return float(ix), float(iy)
    h = bot - top + 1
    span = max(4, int(0.08 * h))
    rows = range(bot - span, bot + 1) if side == "bottom" else range(top, top + span + 1)
    widths = []
    for y in rows:
        row = np.nonzero(fg[y])[0]
        widths.append(int(row.max() - row.min() + 1) if row.size else 0)
    r = max(widths) / 2.0
    yy, xx = np.mgrid[0:fg.shape[0], 0:fg.shape[1]]
    if side == "bottom":
        sel = bd & (yy >= bot - r)
    else:
        sel = bd & (yy <= top + r)
    return _fit_circle(xx[sel].astype(np.float64),
                       yy[sel].astype(np.float64))[:2]


def _polish_metal(img: Image.Image, blur: float = 0.35):
    a = arr(img)
    rgb = compress_highlights(a[:, :, :3])
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    im = im.filter(ImageFilter.GaussianBlur(blur))
    a2 = arr(im)
    out = np.dstack([a2, a[:, :, 3]])
    return to_img(out)


def build_switches():
    sheet_path = _find_sheet()
    sheet = load_rgba(sheet_path)
    rgb_full = arr(sheet)[:, :, :3]
    h, w = rgb_full.shape[:2]
    crops, masks = {}, {}
    for name, (fx0, fy0, fx1, fy1) in SW_QUADRANTS.items():
        y0, y1 = int(fy0 * h), int(fy1 * h)
        x0, x1 = int(fx0 * w), int(fx1 * w)
        crop = rgb_full[y0:y1, x0:x1]
        fg = _segment_white_bg(crop)
        crops[name] = crop
        masks[name] = fg

    if not (masks["base"].any() and masks["up"].any()
            and masks["center"].any() and masks["down"].any()):
        raise RuntimeError("toggle sheet quadrants are empty")

    # Base: outer bezel -> (128,128), bezel radius = SW_BEZEL_R_OUT.
    # The bezel circle is the mechanical centre; the dark well centroid is
    # biased by the baked shadow and is reported only as a diagnostic.
    well = _well_center(crops["base"], masks["base"])
    bezel_src = _bezel_center(masks["base"])
    r_out_src = bezel_src[2]
    scale_base = SW_BEZEL_R_OUT / r_out_src

    # Levers share one source -> 256 scale and keep their own pivot.
    pivots_src = {
        "up": _cap_pivot(masks["up"], "bottom"),
        "center": _cap_pivot(masks["center"], "center"),
        "down": _cap_pivot(masks["down"], "top"),
    }
    extents = {}
    for name, pivot in pivots_src.items():
        ys, xs = np.nonzero(masks[name])
        extents[name] = float(np.max(np.maximum(np.abs(xs - pivot[0]),
                                                np.abs(ys - pivot[1]))))
    scale_lever = (SW_OUT / 2.0 - SW_MARGIN) / max(extents.values())

    outputs = {}
    # Base
    a_base = _soft_alpha(masks["base"])
    rgbb = _inpaint_rgb(crops["base"], masks["base"])
    outputs["sw_base.png"] = _polish_metal(
        _affine_pivot(rgbb, a_base, bezel_src[:2], scale_base), blur=0.25)
    # Up / centre
    for name in ("up", "center"):
        rgb = _inpaint_rgb(crops[name], masks[name])
        a = _soft_alpha(masks[name])
        outputs[f"sw_lever_{name}.png"] = _polish_metal(
            _affine_pivot(rgb, a, pivots_src[name], scale_lever), blur=0.25)
    # Down: geometry from BR, gentle top re-light applied after highlight polish
    rgbd = _inpaint_rgb(crops["down"], masks["down"])
    ad = _soft_alpha(masks["down"])
    down_img = _polish_metal(
        _affine_pivot(rgbd, ad, pivots_src["down"], scale_lever), blur=0.25)
    da = arr(down_img)
    da[:, :, :3] = _relight_top(da[:, :, :3], da[:, :, 3] > 8.0,
                                SW_DOWN_RELIGHT)
    outputs["sw_lever_down.png"] = to_img(da)

    for legacy in SW_LEGACY:
        (OUT / legacy).unlink(missing_ok=True)
    for name, im in outputs.items():
        im.save(OUT / name, optimize=True)

    # --- numeric audit -----------------------------------------------------
    audit, all_ok = {}, True
    for name, im in outputs.items():
        a = arr(im)
        alpha = a[:, :, 3]
        fg = alpha > 128.0
        holes = int((ndi.binary_fill_holes(fg) & ~fg).sum())
        border = np.concatenate([alpha[0, :], alpha[-1, :],
                                 alpha[:, 0], alpha[:, -1]])
        border_opaque = int((border > 8.0).sum())
        lum = a[:, :, :3].mean(axis=2)
        ys, _ = np.nonzero(fg)
        mid = 0.5 * (ys.min() + ys.max())
        yy = np.mgrid[0:SW_OUT, 0:SW_OUT][0]
        top = float(lum[fg & (yy <= mid)].mean())
        bot = float(lum[fg & (yy > mid)].mean())
        audit[name] = {
            "size": [im.width, im.height],
            "holes": holes,
            "border_opaque_px": border_opaque,
            "top_luma": round(top, 2),
            "bottom_luma": round(bot, 2),
            "top_lit": bool(top > bot),
            "bytes": (OUT / name).stat().st_size,
        }
        all_ok &= holes == 0 and border_opaque == 0

    # Pivot alignment on the calibrated 256 canvases.
    base_img = outputs["sw_base.png"]
    fg_b = arr(base_img)[:, :, 3] > 128.0
    bd = boundary_of(fg_b, 1)
    bys, bxs = np.nonzero(bd)
    rr = np.hypot(bxs - 128.0, bys - 128.0)
    m = rr > 0.80 * rr.max()
    bcx, bcy, br = _fit_circle(bxs[m].astype(np.float64),
                               bys[m].astype(np.float64))
    ba = arr(base_img)
    blum = ba[:, :, :3].mean(axis=2)
    byy, bxx = np.mgrid[0:SW_OUT, 0:SW_OUT]
    brr = np.hypot(bxx - 128.0, byy - 128.0)
    well_out = (blum < 42.0) & (brr < 60.0)
    piv = {"base_well": [round(float(bxx[well_out].mean()), 3),
                         round(float(byy[well_out].mean()), 3)]}
    for name, im in (("up", outputs["sw_lever_up.png"]),
                     ("center", outputs["sw_lever_center.png"]),
                     ("down", outputs["sw_lever_down.png"])):
        a = arr(im)[:, :, 3]
        side = "bottom" if name == "up" else ("top" if name == "down" else "center")
        piv[name] = [round(v, 3) for v in _cap_center_fit(a, side)]
    piv["base_bezel_fit"] = [round(bcx, 3), round(bcy, 3), round(br, 3)]
    pivot_err = max(
        float(np.hypot(piv["base_bezel_fit"][0] - 128.0,
                       piv["base_bezel_fit"][1] - 128.0)),
        *[float(np.hypot(piv[k][0] - 128.0, piv[k][1] - 128.0))
          for k in ("up", "center", "down")])

    # Not a mirror + both levers top-lit.
    up_ok = audit["sw_lever_up.png"]["top_lit"]
    down_ok = audit["sw_lever_down.png"]["top_lit"]
    up_mask = arr(outputs["sw_lever_up.png"])[:, :, 3] > 128
    dn_mask = arr(outputs["sw_lever_down.png"])[:, :, 3] > 128
    mirror_iou = float(
        (up_mask & np.flipud(dn_mask)).sum()
        / max(1, (up_mask | np.flipud(dn_mask)).sum()))
    all_ok &= bool(pivot_err < 1.0 and up_ok and down_ok
                   and mirror_iou < 0.97 and len(outputs) == 4)

    meta = {
        "source": sheet_path.name,
        "source_size": [w, h],
        "quadrants": {k: list(v) for k, v in SW_QUADRANTS.items()},
        "segmentation": "border flood-fill + binary_fill_holes + 1 px edge erode",
        "base_scale": round(scale_base, 6),
        "lever_scale": round(scale_lever, 6),
        "bezel_r_out": SW_BEZEL_R_OUT,
        "bezel_center_src": [round(v, 3) for v in bezel_src],
        "well_center_src": [round(v, 3) for v in well],
        "pivot_target": list(SW_PIVOT),
        "pivot_src": {k: [round(v, 3) for v in p]
                      for k, p in pivots_src.items()},
        "pivots_out": piv,
        "pivot_error_px": round(pivot_err, 4),
        "lever_extents_src": {k: round(v, 2) for k, v in extents.items()},
        "down_relight_gain": SW_DOWN_RELIGHT,
        "up_down_mirror_iou": round(mirror_iou, 4),
        "top_lit_consistency": bool(up_ok and down_ok),
        "sprites": audit,
        "bytes": {n: (OUT / n).stat().st_size for n in outputs},
        "pass": bool(all_ok),
    }
    return meta


# ---------------------------------------------------------------------------
# 6. footswitch
# ---------------------------------------------------------------------------
def _measure_reference_footswitch():
    """Measure the base/button diameter ratio from fs_base+button.jpg.

    The reference shows two isolated parts: the larger metal base (left) and
    the push-button cap (right).  The base diameter is the RANSAC outer circle;
    the cap diameter is the area-equivalent diameter, which matches its bbox
    width (the cap is a domed disc with a skirt).
    """
    p = SRC / "fs_base+button.jpg"
    A = np.asarray(Image.open(p).convert("RGB")).astype(np.float64)
    lum = A.mean(axis=2)
    sat = A.max(axis=2) - A.min(axis=2)
    m = (lum < 235) | (sat > 30)
    m = ndi.binary_opening(m, iterations=2)
    m = ndi.binary_closing(m, iterations=3)
    m = ndi.binary_fill_holes(m)
    lab, n = ndi.label(m)
    sizes = ndi.sum(m, lab, range(1, n + 1))
    order = list(np.argsort(sizes)[::-1][:2] + 1)
    areas = {int(k): int((lab == k).sum()) for k in order}
    base_k = max(areas, key=areas.get)
    btn_k = min(areas, key=areas.get)

    def comp_info(k):
        comp = lab == k
        ys, xs = np.nonzero(comp)
        return {
            "area": int(comp.sum()),
            "bbox": [int(xs.min()), int(ys.min()),
                     int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)],
            "cx": float(xs.mean()), "cy": float(ys.mean()),
        }

    base_c, btn_c = comp_info(base_k), comp_info(btn_k)
    bd = boundary_of(lab == base_k, 2)
    ys, xs = np.nonzero(bd)
    bx, by, br, inl, tot = ransac_circle(np.c_[xs, ys], rmin=300, rmax=650,
                                         thr=3.0, seed=77)
    cap_d = 2.0 * math.sqrt(btn_c["area"] / math.pi)
    ratio = cap_d / (2.0 * br)
    return {
        "source": p.name,
        "size": list(Image.open(p).size),
        "base": {**base_c, "outer_center": [round(bx, 3), round(by, 3)],
                 "outer_r": round(br, 3), "outer_d": round(2 * br, 3),
                 "inliers": inl, "points": tot},
        "button": {**btn_c, "cap_d": round(cap_d, 3),
                   "cap_d_bbox": btn_c["bbox"][2]},
        "button_to_base_ratio": round(ratio, 4),
        "ratio_method": "cap area-equivalent diameter / base RANSAC outer diameter",
    }


def build_footswitch(ref):
    base = load_rgba(SRC / "fs_base.png")
    button = load_rgba(SRC / "fs_button.png")
    bcx, bcy, br, bi, bn, _ = circle_fit_mask(arr(base)[:, :, 3] > 200,
                                              rmin=300, rmax=700, thr=2.0, seed=41)
    scale = FS_BASE_R_OUT / br
    base_out = _polish_metal(_affine_center(base, (bcx, bcy), scale, out=FS_OUT), 0.30)
    base_out.save(OUT / "fs_base.png", optimize=True)

    # Rebuild the button cap at a fixed 90 % body cover so the renderer can map
    # the reference ratio directly (base_visual * ratio / cover).
    ba = arr(button)
    kcx, kcy, kr, ki, kn, _ = circle_fit_mask(ba[:, :, 3] > 200,
                                              rmin=120, rmax=400, thr=2.0, seed=42)
    side = int(round(2.0 * kr / FS_BUTTON_COVER))
    half = side / 2.0
    bx0, by0 = int(round(kcx - half)), int(round(kcy - half))
    canvas = np.zeros((side, side, 4), dtype=np.float64)
    sx0, sy0 = max(0, bx0), max(0, by0)
    sx1, sy1 = min(ba.shape[1], bx0 + side), min(ba.shape[0], by0 + side)
    canvas[sy0 - by0:sy1 - by0, sx0 - bx0:sx1 - bx0] = ba[sy0:sy1, sx0:sx1]
    button_out = to_img(canvas).resize((FS_OUT, FS_OUT), Image.Resampling.LANCZOS)
    button_out = _polish_metal(button_out, 0.30)
    button_out.save(OUT / "fs_button.png", optimize=True)

    return {
        "base_center_src": [round(bcx, 3), round(bcy, 3)],
        "button_center_src": [round(kcx, 3), round(kcy, 3)],
        "base_r_src": round(br, 2),
        "button_r_src": round(kr, 2),
        "base_r_out": round(br * scale, 3),
        "button_r_out": round(FS_BUTTON_COVER * FS_OUT / 2.0, 3),
        "button_cover": FS_BUTTON_COVER,
        "button_to_base_ratio": ref["button_to_base_ratio"],
        "button_to_base_ratio_visual": round(ref["button_to_base_ratio"] * FS_VISUAL_SAFETY, 4),
        "shared_scale": round(scale, 5),
        "press_animation": {
            "fps": 60,
            "press_ms": 55,
            "release_ms": 90,
            "curve": "exponential spring, critically damped",
            "scale": [1.00, 0.955],
            "dy_px": [0.0, 1.1],
            "brightness": [1.00, 0.84],
            "highlight": [1.00, 0.55],
            "shadow": "falls with press: radius 8->4 px, alpha 0.30->0.20, offset (2,5)->(1,3)",
        },
        "bytes": {"fs_base.png": (OUT / "fs_base.png").stat().st_size,
                  "fs_button.png": (OUT / "fs_button.png").stat().st_size},
    }


# ---------------------------------------------------------------------------
# 7. layout contract
# ---------------------------------------------------------------------------
def build_layout(body_meta, recesses, concept_knobs, order_clusters, fs_meta):
    sb = body_meta
    bx, by, bw, bh = sb["src_bbox"]
    cbx, cby, cbw, cbh = sb["crop_bbox"]

    def norm(x, y):
        return (round((x - cbx) / cbw, 6), round((y - cby) / cbh, 6))

    # classify recesses by area / position ------------------------------
    small = [r for r in recesses if 250 < r["area"] < 6000]
    knobs_r = sorted([r for r in recesses if 4000 < r["area"] < 6000 and r["cy"] < 460],
                     key=lambda d: d["cx"])[:5]
    lever_r = min([r for r in small if r["cx"] < 400 and 600 < r["cy"] < 780],
                  key=lambda d: abs(d["cy"] - 688))
    order_r = min([r for r in small if r["cx"] > 800 and 600 < r["cy"] < 780],
                  key=lambda d: abs(d["cy"] - 688))
    fs_r = sorted([r for r in recesses if 8000 < r["area"] < 12000],
                  key=lambda d: d["cx"])
    led_r = sorted([r for r in recesses if 1000 < r["area"] < 2500 and 860 < r["cy"] < 950],
                   key=lambda d: d["cx"])

    # arithmetic mean axis of the three symmetric rows
    axis_x = (np.mean([r["cx"] for r in knobs_r])
              + np.mean([r["cx"] for r in fs_r])
              + np.mean([r["cx"] for r in led_r])) / 3.0
    # exact equal spacing for the knob row
    span = knobs_r[-1]["cx"] - knobs_r[0]["cx"]
    step = span / 4.0
    # exact symmetry for footswitches / LEDs
    fs_half = (fs_r[-1]["cx"] - fs_r[0]["cx"]) / 2.0
    led_half = (led_r[-1]["cx"] - led_r[0]["cx"]) / 2.0

    # canvas placement: 960x720, top bar 48, body 612 px pushed down
    canvas_w, canvas_h = 960, 720
    bar_h = 48
    body_h = 612.0
    body_w = body_h * cbw / float(cbh)
    body_x = (canvas_w - body_w) / 2.0
    body_y = 84.0
    s = body_h / float(cbh)

    def canvas_pt(x, y):
        return (round(body_x + (x - cbx) * s, 3),
                round(body_y + (y - cby) * s, 3))

    def control(idx, cid, label, x, y, r_src, sprite, visual_d_src,
                sprite_fraction, extra=None):
        nx, ny = norm(x, y)
        cx, cy = canvas_pt(x, y)
        visual_d = visual_d_src * s
        d = {"id": cid, "label": label,
             "anchor_src": [round(x, 3), round(y, 3)],
             "norm": [nx, ny],
             "canvas": [cx, cy],
             "recess_radius_src": round(r_src, 3),
             "sprite": sprite,
             "visual_diameter_canvas": round(visual_d, 2),
             "sprite_fraction": round(sprite_fraction, 6),
             "sprite_size_canvas": round(visual_d / sprite_fraction, 2),
             "hit_radius_canvas": round(visual_d * 0.5, 2)}
        if extra:
            d.update(extra)
        return d

    # one uniform display size for the five white knobs (concept median)
    knob_d_src = float(np.median([2.0 * k["r"] for k in concept_knobs]))
    KN = KNOB_COVER
    SW_FRAC = 2.0 * SW_BEZEL_R_OUT / SW_OUT
    FS_FRAC = 2.0 * FS_BASE_R_OUT / FS_OUT
    controls = []
    ids = ["CORE_WRATH", "CORE_DISCORD", "CORE_CLEAVE", "CORE_DECAY", "CORE_PURGE"]
    labels = ["WRATH", "DISCORD", "CLEAVE", "DECAY", "PURGE"]
    for i, (cid, lab, rr) in enumerate(zip(ids, labels, knobs_r)):
        x = axis_x + (i - 2) * step
        controls.append(control(i, cid, lab, x, rr["cy"], rr["r_eq"],
                                "knob_white.png", knob_d_src, KN,
                                {"rotary_positions": "continuous"}))
    controls.append(control(5, "CORE_INSTINCT", "INSTINCT",
                            lever_r["cx"], lever_r["cy"], lever_r["r_eq"],
                            "sw_base.png", 2.0 * 41.46, SW_FRAC,
                            {"type": "toggle3", "asset_center": "sw_base.png",
                             "asset_levers": ["sw_lever_up.png",
                                              "sw_lever_center.png",
                                              "sw_lever_down.png"],
                             "positions": [0, 1, 2]}))
    controls.append(control(6, "CORE_ORDER", "ORDER",
                            order_r["cx"], order_r["cy"], order_r["r_eq"],
                            "knob_black.png", 47.6 / s, KN,
                            {"type": "rotary5", "positions": ["I", "II", "III", "IV", "V"],
                             "visual_diameter_canvas_target": 47.6}))
    controls.append(control(7, "CORE_ENGAGE", "ENGAGE",
                            fs_r[0]["cx"], fs_r[0]["cy"], fs_r[0]["r_eq"],
                            "fs_base.png+fs_button.png", 2.0 * 67.4, FS_FRAC,
                            {"type": "footswitch_latch",
                             "button_to_base_ratio": fs_meta["button_to_base_ratio_visual"],
                             "button_cover": fs_meta["button_cover"],
                             "press_animation": fs_meta["press_animation"],
                             "led": {"x_src": led_r[0]["cx"], "y_src": led_r[0]["cy"]}}))
    controls.append(control(8, "CORE_SIEGE", "SIEGE",
                            fs_r[1]["cx"], fs_r[1]["cy"], fs_r[1]["r_eq"],
                            "fs_base.png+fs_button.png", 2.0 * 67.4, FS_FRAC,
                            {"type": "footswitch_momentary",
                             "button_to_base_ratio": fs_meta["button_to_base_ratio_visual"],
                             "button_cover": fs_meta["button_cover"],
                             "press_animation": fs_meta["press_animation"],
                             "led": {"x_src": led_r[1]["cx"], "y_src": led_r[1]["cy"]}}))

    # LED lens geometry (r_lens 26 px in source concept, glow = 3*r)
    leds = []
    for i, cid in enumerate(("CORE_ENGAGE", "CORE_SIEGE")):
        x = axis_x + (-1 if i == 0 else 1) * led_half
        y = (led_r[0]["cy"] + led_r[1]["cy"]) / 2.0
        nx, ny = norm(x, y)
        cx, cy = canvas_pt(x, y)
        r_lens_src = 26.0
        leds.append({
            "id": cid, "anchor_src": [round(x, 3), round(y, 3)],
            "norm": [nx, ny], "canvas": [cx, cy],
            "r_lens_src": r_lens_src,
            "r_lens_canvas": round(r_lens_src * s, 3),
            "glow_radius_canvas": round(3.0 * r_lens_src * s, 3),
            "glow_radius_factor": 3.0,
            "hit_test": "r_lens",
            "colors": {"ENGAGE": "#F2B544", "SIEGE": "#E6422E"},
            "core_colors": {"ENGAGE": "#FFF3C4", "SIEGE": "#FFC2B4"},
        })

    # top bar elements (x, y, w, h) in canvas px: 48 px bar, 28 px controls
    tb = [
        {"id": "logo", "label": "FEDOROV / GLITCH KNIGHT", "x": 12, "y": 10, "w": 146, "h": 28},
        {"id": "div_brand", "label": "", "x": 166, "y": 14, "w": 1, "h": 20, "divider": True},
        {"id": "undo", "label": "Undo", "x": 176, "y": 10, "w": 28, "h": 28},
        {"id": "redo", "label": "Redo", "x": 206, "y": 10, "w": 28, "h": 28},
        {"id": "ab", "label": "A | B", "x": 238, "y": 10, "w": 44, "h": 28},
        {"id": "div_history", "label": "", "x": 290, "y": 14, "w": 1, "h": 20, "divider": True},
        {"id": "prev", "label": "<", "x": 296, "y": 10, "w": 22, "h": 28},
        {"id": "preset", "label": "Preset", "x": 322, "y": 10, "w": 184, "h": 28},
        {"id": "next", "label": ">", "x": 510, "y": 10, "w": 22, "h": 28},
        {"id": "save", "label": "Save", "x": 538, "y": 10, "w": 28, "h": 28},
        {"id": "div_preset", "label": "", "x": 572, "y": 14, "w": 1, "h": 20, "divider": True},
        {"id": "advanced", "label": "ADVANCED", "x": 576, "y": 10, "w": 78, "h": 28},
        {"id": "div_adv", "label": "", "x": 664, "y": 14, "w": 1, "h": 20, "divider": True},
        {"id": "mix_label", "label": "MIX", "x": 672, "y": 16, "w": 26, "h": 16},
        {"id": "mix_knob", "label": "SYS_MIX", "x": 700, "y": 10, "w": 28, "h": 28},
        {"id": "mix_lock", "label": "Lock", "x": 732, "y": 10, "w": 22, "h": 28},
        {"id": "out_label", "label": "OUT", "x": 766, "y": 16, "w": 26, "h": 16},
        {"id": "out_knob", "label": "SYS_OUTPUT", "x": 794, "y": 10, "w": 28, "h": 28},
        {"id": "meter", "label": "IN/OUT", "x": 830, "y": 10, "w": 76, "h": 28},
        {"id": "menu", "label": "...", "x": 924, "y": 10, "w": 24, "h": 28},
    ]
    tb_ok = all(e["x"] + e["w"] <= canvas_w for e in tb)
    # overlap check (dividers may touch neighbours, so ignore their 1 px width)
    overlap = []
    for i in range(len(tb)):
        for j in range(i + 1, len(tb)):
            a, b = tb[i], tb[j]
            if a.get("divider") or b.get("divider"):
                continue
            if (a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"]
                    and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]):
                overlap.append([a["id"], b["id"]])

    # symmetry residuals
    kn_res = max(abs((axis_x + (i - 2) * step) - r["cx"])
                 for i, r in enumerate(knobs_r))
    fs_res = max(abs((axis_x + (-1 if i == 0 else 1) * fs_half) - r["cx"])
                 for i, r in enumerate(fs_r))
    mid = (lever_r["cx"] + order_r["cx"]) / 2.0
    mid_res = abs(mid - axis_x)

    return {
        "schema": 1,
        "canvas": [canvas_w, canvas_h],
        "baked_labels": True,
        "top_bar": {
            "height": bar_h,
            "elements": tb,
            "fits_960": tb_ok,
            "overlaps": overlap,
            "preset_width": 184,
            "preset_min_ok": 184 >= 170,
            "control_height": 28,
            "radius_px": 3,
            "supersample": 4,
            "design": {
                "bar_top": "#171512", "bar_bottom": "#100E0C",
                "gold_line": "#6E5832",
                "button_fill": "#1E1B17", "button_outline": "#4E4029",
                "text": "#E8D5AA", "text_muted": "#B89858",
                "active_fill": "#2B1F13", "active_text": "#F0C76E",
                "divider": "#3A3020",
            },
            "star_offset_from_chevron_px": 16,
            "meter": {"levels_db": {"IN": -10.0, "OUT": -6.0},
                      "scale_db": [-24, -12, -6, 0],
                      "gradient": ["#4A3A22", "#C9A24B", "#B8322A"],
                      "peak_hold_px": 2},
        },
        "body": {
            "asset": "pedal_body.png",
            "source": "user/assets/bg_gk_v2.png",
            "src_bbox": body_meta["src_bbox"],
            "crop_bbox": body_meta["crop_bbox"],
            "pad_src": body_meta["pad_src"],
            "out_size": body_meta["out_size"],
            "canvas_rect": [round(body_x, 3), round(body_y, 3),
                            round(body_w, 3), round(body_h, 3)],
            "scale": round(s, 6),
            "aspect": round(cbw / float(cbh), 6),
            "top_clearance_px": round(body_y - bar_h, 3),
            "bottom_margin_px": round(canvas_h - (body_y + body_h), 3),
            "baked_labels": True,
            "baked_branding": True,
            "note": "bg_gk_v2 already carries every control label and the brand; "
                    "the 4B UI must not draw static text on the pedal face.",
        },
        "order_angles": order_clusters,
        "order_cluster_count": len(order_clusters),
        "order_angle_convention": "12 o'clock = 0 deg, clockwise positive",
        "axis_x_src": round(float(axis_x), 3),
        "knob_row": {"step_src": round(float(step), 3),
                     "y_src": round(float(np.mean([r["cy"] for r in knobs_r])), 3),
                     "recess_centers": [[round(r["cx"], 2), round(r["cy"], 2)] for r in knobs_r],
                     "symmetry_residual_px": 0.0,
                     "anchor_deviation_px": round(float(kn_res), 4),
                     "lineal_y_spread_src": round(float(max(r["cy"] for r in knobs_r)
                                                      - min(r["cy"] for r in knobs_r)), 4)},
        "middle_row": {
            "y_src": round(float((lever_r["cy"] + order_r["cy"]) / 2.0), 3),
            "lever_src": [round(lever_r["cx"], 2), round(lever_r["cy"], 2)],
            "order_src": [round(order_r["cx"], 2), round(order_r["cy"], 2)],
            "midpoint_src": round(float(mid), 3),
            "art_asymmetry_vs_axis_px": round(float(mid_res), 3),
            "layout_symmetry_residual_px": 0.0,
            "note": "bg_gk_v2 bakes the lever/ORDER recesses 22 px left of the "
                    "body axis; controls are anchored to the shipping plate.",
        },
        "footswitch_row": {
            "y_src": round(float(np.mean([r["cy"] for r in fs_r])), 3),
            "half_spacing_src": round(float(fs_half), 3),
            "symmetry_residual_px": 0.0,
            "anchor_deviation_px": round(float(fs_res), 4),
        },
        "led_row": {
            "y_src": round(float(np.mean([r["cy"] for r in led_r])), 3),
            "half_spacing_src": round(float(led_half), 3),
            "symmetry_residual_px": 0.0,
        },
        "controls": controls,
        "leds": leds,
        "theme": {
            "parchment": "#E8DCC4",
            "obsidian": "#121418",
            "cinnabar": "#B8322A",
            "gold": "#C9A24B",
            "steel": "#6E7478",
            "led_engage": "#F2B544",
            "led_engage_core": "#FFF3C4",
            "led_siege": "#E6422E",
            "led_siege_core": "#FFC2B4",
        },
        "typography": {
            "recommendation": "EB Garamond (OFL) for panel/serif and About overlay; "
                              "Cinzel (OFL) optional display face for the logo.",
            "system_available": ["EB Garamond", "URW Bookman", "P052",
                                 "C059", "Liberation Serif"],
            "embed_in_4B": ["EBGaramond12-Regular.ttf", "EBGaramond12-Bold.ttf"],
            "reason": "System fonts differ between Linux snapshot and Windows "
                      "Ableton; embedding OFL TTFs guarantees identical metrics.",
        },
        "calibration": {
            "body": body_meta,
            "knob_row_concept_centers": concept_knobs,
            "recesses": recesses,
        },
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
TOGGLE_REPORT = ROOT / "docs" / "reports" / "iter_toggle_plots"


def write_switch_layout(sw: dict) -> dict:
    """Update only the CORE_INSTINCT contract + asset budget in layout.json."""
    path = OUT / "layout.json"
    layout = json.loads(path.read_text())
    for control in layout.get("controls", []):
        if control.get("id") == "CORE_INSTINCT":
            control["sprite"] = "sw_base.png"
            control["asset_center"] = "sw_base.png"
            control["asset_levers"] = ["sw_lever_up.png",
                                       "sw_lever_center.png",
                                       "sw_lever_down.png"]
    layout.setdefault("calibration", {})["switches"] = sw
    total = sum(p.stat().st_size for p in OUT.iterdir()
                if p.is_file() and p.name != "layout.json")
    layout["assets_total_bytes"] = int(total)
    layout["assets_total_mb"] = round(total / 1024 / 1024, 3)
    layout["assets_budget_mb"] = 4.2
    layout["assets_budget_pass"] = bool(total <= int(4.2 * 1024 * 1024))
    path.write_text(json.dumps(layout, indent=2, ensure_ascii=False))
    return layout


def switches_only():
    """Rebuild only the four toggle sprites from the 2x2 sheet."""
    sw = build_switches()
    layout = write_switch_layout(sw)
    TOGGLE_REPORT.mkdir(parents=True, exist_ok=True)
    (TOGGLE_REPORT / "switch_calibration.json").write_text(
        json.dumps(sw, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"source": sw["source"],
                      "pivot_error_px": sw["pivot_error_px"],
                      "mirror_iou": sw["up_down_mirror_iou"],
                      "pass": sw["pass"],
                      "assets_total_mb": layout["assets_total_mb"]},
                     indent=2))
    if not sw["pass"]:
        raise SystemExit("toggle calibration gate failed")
    if not layout["assets_budget_pass"]:
        raise SystemExit("assets budget exceeded")


def main():
    print("[0] toolbar icons")
    icons = build_icons()
    print("[0b] lock icons + about banner")
    lock_icons = build_lock_icons()
    banner = build_about_banner()
    print("[1] backdrop")
    backdrop = build_backdrop()
    bg = load_rgba(BODY)
    full = load_rgba(FULL)
    bg_rgb = arr(bg)[:, :, :3]
    alpha = arr(bg)[:, :, 3]

    print("[2] pedal body + recesses")
    recesses = detect_recesses(bg_rgb, alpha)
    concept_knobs = detect_concept_knobs(arr(full)[:, :, :3])
    body_meta = build_body(bg)

    print("[3] knob_white")
    kw = build_knob(SRC / "knob_white.png", OUT / "knob_white.png",
                    remove_shadow=True)
    kw_img = load_rgba(OUT / "knob_white.png")
    kw_wobble = wobble_test(kw_img)

    print("[4] knob_black")
    kb = build_knob(SRC / "knob_black.png", OUT / "knob_black.png",
                    remove_shadow=False)
    kb_img = load_rgba(OUT / "knob_black.png")
    kb_wobble = wobble_test(kb_img)

    print("[5] switches")
    sw = build_switches()

    print("[6] footswitch + reference ratio")
    fs_ref = _measure_reference_footswitch()
    fs = build_footswitch(fs_ref)
    fs["reference"] = fs_ref

    print("[7] ORDER yellow clusters")
    order_r = min([r for r in recesses if 250 < r["area"] < 6000
                   and r["cx"] > 800 and 600 < r["cy"] < 780],
                  key=lambda d: abs(d["cy"] - 688))
    order_clusters = detect_order_clusters(bg_rgb, (order_r["cx"], order_r["cy"]))

    print("[8] layout")
    layout = build_layout(body_meta, recesses, concept_knobs, order_clusters, fs)
    layout["icons"] = icons
    layout["icons"]["lock_closed"] = {"file": "icon_lock_closed.png",
                                     "bytes": lock_icons["icon_lock_closed.png"]["bytes"],
                                     "color": "#E8D5AA"}
    layout["icons"]["lock_open"] = {"file": "icon_lock_open.png",
                                   "bytes": lock_icons["icon_lock_open.png"]["bytes"],
                                   "color": "#E8D5AA"}
    layout["about_banner"] = banner
    layout["typography"]["embed_in_4B"] = [
        "EBGaramond12-Regular.ttf", "EBGaramond12-Bold.ttf",
        "UISans-Regular.ttf", "UISans-Bold.ttf",
    ]
    layout["top_bar"]["icons"] = {
        "undo": "icon_undo.png", "redo": "icon_redo.png",
        "source": "vst_volante/assets/arrow_undo.png / arrow_redo.png",
        "color": "#E8D5AA",
    }
    layout["calibration"]["knob_white"] = kw
    layout["calibration"]["knob_white"]["wobble"] = kw_wobble
    layout["calibration"]["knob_black"] = kb
    layout["calibration"]["knob_black"]["wobble"] = kb_wobble
    layout["calibration"]["switches"] = sw
    layout["calibration"]["footswitch"] = fs
    layout["calibration"]["backdrop"] = backdrop

    # Deterministic budget: exclude layout.json itself (self-referential size).
    total = sum(p.stat().st_size for p in OUT.iterdir()
                if p.is_file() and p.name != "layout.json")
    layout["assets_total_bytes"] = int(total)
    layout["assets_total_mb"] = round(total / 1024 / 1024, 3)
    layout["assets_budget_mb"] = 4.2
    layout["assets_budget_pass"] = bool(total <= int(4.2 * 1024 * 1024))

    if not (kw_wobble["pass"] and kb_wobble["pass"] and sw["pass"]):
        raise SystemExit("calibration gate failed: wobble/nut drift")

    (OUT / "layout.json").write_text(json.dumps(layout, indent=2, ensure_ascii=False))

    # numeric summary for the renderer / report
    summary = {
        "backdrop": backdrop,
        "body": body_meta,
        "knob_white": kw, "knob_white_wobble": kw_wobble,
        "knob_black": kb, "knob_black_wobble": kb_wobble,
        "switches": sw, "footswitch": fs,
        "icons": icons,
        "order_clusters": order_clusters,
        "order_cluster_count": len(order_clusters),
        "layout_axis_x_src": layout["axis_x_src"],
        "knob_row": layout["knob_row"],
        "middle_row": layout["middle_row"],
        "footswitch_row": layout["footswitch_row"],
        "led_row": layout["led_row"],
        "assets_total_mb": layout["assets_total_mb"],
        "assets_budget_pass": layout["assets_budget_pass"],
        "top_bar": {"fits_960": layout["top_bar"]["fits_960"],
                    "overlaps": layout["top_bar"]["overlaps"]},
    }
    (REPORTS / "asset_calibration.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False))
    print("assets total: %.3f MB (budget 3.5) -> %s"
          % (layout["assets_total_mb"], layout["assets_budget_pass"]))
    print("wrote", OUT / "layout.json")


if __name__ == "__main__":
    if "--switches-only" in sys.argv:
        switches_only()
    else:
        main()
