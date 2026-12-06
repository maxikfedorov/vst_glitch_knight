#!/usr/bin/env python3
"""Glitch Knight — media asset pipeline (Iteration M2).

Idempotent converter that turns the raw art in ``user/media/`` into the
release-ready web images and Windows NSIS bitmaps used by the repository.

Iteration M2 additions
----------------------
* Five medieval schematic plates (Plates I–V) are converted to TrueColor RGB
  WebP at a fixed 1600 px width with the native aspect ratio preserved.
* The four M1 photo banners and the GitHub social preview are promoted from
  indexed 8-bit PNG to TrueColor RGB WebP / JPEG.  The obsolete ``.png``
  duplicates are deleted so no dead paths survive.
* ``brand_crest`` and ``app_icon_256`` stay TrueColor RGBA PNG.

Design rules
------------
* ``user/media/`` is strictly read-only; nothing is ever written there.
* The real source format is detected from the file signature (Pillow), never
  from the misleading ``.jpg`` extension.
* Every output is deterministic: re-running the script with unchanged sources
  produces byte-identical web images / BMPs and an equivalent ICO.
* If a source slot is missing (or empty), an on-brand medieval placeholder is
  rendered at the exact target resolution and flagged ``PLACEHOLDER`` in JSON.
* Every generated artifact is verified after writing: exact pixel dimensions
  (or exact width for aspect-preserving plates), TrueColor ``RGB`` for all
  photographs and plates, 24-bit uncompressed RGB for NSIS BMPs, all 7 ICO
  layers, and web weight budgets.  The machine-readable result is dumped to
  JSON (``PASS``/``FAIL``).

Usage
-----
    .venv/bin/python src/scripts/prepare_media_assets.py
    .venv/bin/python src/scripts/prepare_media_assets.py --only hero_banner
    .venv/bin/python src/scripts/prepare_media_assets.py --force-placeholder
    .venv/bin/python src/scripts/prepare_media_assets.py --json-out path.json

Exit code is 0 only when every slot passes verification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

# ---------------------------------------------------------------------------
# Brand palette (docs/MANIFEST.md)
# ---------------------------------------------------------------------------
OBSIDIAN = (0x0F, 0x11, 0x15)
OBSIDIAN_2 = (0x1B, 0x17, 0x13)
PARCHMENT = (0xD8, 0xC7, 0xA4)
VERMILION = (0x9E, 0x2A, 0x2B)
GOLD = (0xC9, 0xA2, 0x4B)
GOLD_DARK = (0x8A, 0x6B, 0x2E)
INK = (0x23, 0x1B, 0x14)

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
FONT_SERIF_BOLD = FONT_DIR / "DejaVuSerif-Bold.ttf"
FONT_SERIF = FONT_DIR / "DejaVuSerif.ttf"
FONT_SANS = FONT_DIR / "DejaVuSans.ttf"
FONT_SANS_BOLD = FONT_DIR / "DejaVuSans-Bold.ttf"

SOURCE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")

# Branding slots that may ship an explicit `*_v2.*` refresh in user/media/.
V2_SLOTS = ("app_icon_src", "brand_crest", "nsis_header_src")

# M1 indexed PNG artifacts that must not survive the M2 TrueColor upgrade.
STALE_M1_PNGS = (
    "hero_banner.png",
    "github_social_preview.png",
    "pedal_showcase.png",
    "promo_studio_rig.png",
    "promo_alchemical_signal.png",
)


# ---------------------------------------------------------------------------
# Slot definitions
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class WebSpec:
    slot: str
    out: str
    width: int
    height: int
    max_kb: int
    keep_alpha: bool = False
    mode: str = "cover"  # cover = center-crop, fill = resize whole frame
    fmt: str = "PNG"     # PNG | WEBP | JPEG
    quality: int = 90
    # Exact source filename when the slot name does not match the file stem.
    source_name: str | None = None
    stale: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlateSpec:
    """Medieval schematic plate: fixed width, native aspect ratio preserved."""

    slot: str
    out: str
    width: int
    max_kb: int = 550
    quality_ladder: tuple[int, ...] = (92, 88, 85)
    source_name: str | None = None
    placeholder_size: tuple[int, int] = (1600, 893)


@dataclass(frozen=True)
class IconSpec:
    slot: str
    ico_out: str
    png_out: str
    png_size: int = 256
    ico_sizes: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)


@dataclass(frozen=True)
class BmpSpec:
    slot: str
    out: str
    width: int
    height: int


WEB_SPECS: tuple[WebSpec, ...] = (
    WebSpec(
        "hero_banner", "docs/images/hero_banner.webp", 1920, 823, 500,
        fmt="WEBP", quality=90, stale=("docs/images/hero_banner.png",),
    ),
    WebSpec(
        "github_social_preview", "docs/images/github_social_preview.jpg", 1280, 640, 500,
        fmt="JPEG", quality=92, stale=("docs/images/github_social_preview.png",),
    ),
    WebSpec(
        "pedal_showcase", "docs/images/pedal_showcase.webp", 1600, 900, 450,
        fmt="WEBP", quality=90, stale=("docs/images/pedal_showcase.png",),
    ),
    WebSpec(
        "promo_studio_rig", "docs/images/promo_studio_rig.webp", 1600, 900, 450,
        fmt="WEBP", quality=90, stale=("docs/images/promo_studio_rig.png",),
    ),
    WebSpec(
        "promo_alchemical_signal", "docs/images/promo_alchemical_signal.webp", 1600, 900, 450,
        fmt="WEBP", quality=90, stale=("docs/images/promo_alchemical_signal.png",),
    ),
    WebSpec("brand_crest", "docs/images/brand_crest.png", 512, 512, 0, keep_alpha=True),
)

PLATE_SPECS: tuple[PlateSpec, ...] = (
    PlateSpec(
        "plate_1_signal_flow", "docs/images/plate_1_signal_flow.webp", 1600,
        source_name="plate_1_signal_flow.jpg",
    ),
    PlateSpec(
        "plate_2_preamp_alchemy", "docs/images/plate_2_preamp_alchemy.webp", 1600,
        source_name="Plate II. Alchemy of Pre-Amp.jpg",
    ),
    PlateSpec(
        "plate_3_five_orders", "docs/images/plate_3_five_orders.webp", 1600,
        source_name="Plate_3_codex.jpg",
    ),
    PlateSpec(
        "plate_4_anatomy_relic", "docs/images/plate_4_anatomy_relic.webp", 1600,
        source_name="Plate IV. Anatomy of the Relic.jpg",
    ),
    PlateSpec(
        "plate_5_dynamics_kinetics", "docs/images/plate_5_dynamics_kinetics.webp", 1600,
        source_name="Plate V. DI-Brain, SIEGE & PURGE.jpg",
    ),
)

ICON_SPEC = IconSpec(
    "app_icon_src",
    "installer/assets/glitch_knight.ico",
    "docs/images/app_icon_256.png",
)

BMP_SPECS: tuple[BmpSpec, ...] = (
    BmpSpec("nsis_wizard_src", "installer/assets/nsis_wizard.bmp", 164, 314),
    BmpSpec("nsis_header_src", "installer/assets/nsis_header.bmp", 150, 57),
)

SLOT_LABELS = {
    "hero_banner": "GLITCH KNIGHT",
    "github_social_preview": "PRE-AMP SIGNAL MUTATOR",
    "pedal_showcase": "THE PEDAL",
    "promo_studio_rig": "PRE-AMP SIGNAL CHAIN",
    "promo_alchemical_signal": "ALCHEMICAL SIGNAL SCROLL",
    "plate_1_signal_flow": "SIGNAL FLOW",
    "plate_2_preamp_alchemy": "ALCHEMY OF PRE-AMP",
    "plate_3_five_orders": "CODEX OF THE FIVE ORDERS",
    "plate_4_anatomy_relic": "ANATOMY OF THE RELIC",
    "plate_5_dynamics_kinetics": "DI-BRAIN · SIEGE · PURGE",
    "brand_crest": "HOUSE FEDOROV",
    "app_icon_src": "GLITCH KNIGHT",
    "nsis_wizard_src": "GLITCH KNIGHT",
    "nsis_header_src": "GLITCH KNIGHT",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(path), max(1, size))
    except OSError:  # pragma: no cover - fonts are expected on the host
        return ImageFont.load_default()


def _text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0], box[3] - box[1]


def _fit_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    path: Path,
    max_w: int,
    start: int,
    min_size: int = 8,
) -> ImageFont.FreeTypeFont:
    size = max(min_size, start)
    while size > min_size:
        font = _font(path, size)
        if _text_size(draw, text, font)[0] <= max_w:
            return font
        size = int(size * 0.92)
    return _font(path, min_size)


def _centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    box: tuple[int, int, int, int],
    fill: tuple[int, int, int],
    stroke_width: int = 0,
    stroke_fill: tuple[int, int, int] | None = None,
) -> None:
    tw, th = _text_size(draw, text, font)
    x = box[0] + (box[2] - box[0] - tw) / 2
    y = box[1] + (box[3] - box[1] - th) / 2
    draw.text(
        (x, y),
        text,
        font=font,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=stroke_fill,
    )


def _find_source(media_dir: Path, slot: str, source_name: str | None = None) -> Path | None:
    if not media_dir.is_dir():
        return None
    if source_name is not None:
        candidate = media_dir / source_name
        return candidate if candidate.is_file() else None
    stems = [f"{slot}_v2", slot] if slot in V2_SLOTS else [slot]
    for stem in stems:
        matches = sorted(
            p for p in media_dir.iterdir()
            if p.is_file()
            and p.stem == stem
            and p.suffix.lower() in SOURCE_EXTENSIONS
        )
        if matches:
            return matches[0]
    return None


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_rgba(path: Path) -> Image.Image:
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        return im.convert("RGBA")


def _inspect(path: Path) -> dict:
    with Image.open(path) as im:
        return {"format": im.format, "size": list(im.size), "mode": im.mode}


def _composite(img: Image.Image, background: tuple[int, int, int] = OBSIDIAN) -> Image.Image:
    if img.mode == "RGBA" and img.getextrema()[3][0] < 255:
        base = Image.new("RGB", img.size, background)
        base.paste(img, mask=img.getchannel("A"))
        return base
    return img.convert("RGB")


def _center_cover(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Center-crop to the target aspect ratio, then high-quality resize."""
    tw, th = size
    sw, sh = img.size
    target_ratio = tw / th
    src_ratio = sw / sh
    if src_ratio > target_ratio:
        new_w = int(round(sh * target_ratio))
        left = (sw - new_w) // 2
        img = img.crop((left, 0, left + new_w, sh))
    elif src_ratio < target_ratio:
        new_h = int(round(sw / target_ratio))
        top = (sh - new_h) // 2
        img = img.crop((0, top, sw, top + new_h))
    return img.resize((tw, th), Image.Resampling.LANCZOS)


def _resize_to_width(img: Image.Image, width: int) -> Image.Image:
    sw, sh = img.size
    height = max(1, int(round(width * sh / sw)))
    return img.resize((width, height), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# Placeholder renderer (on-brand medieval stand-in)
# ---------------------------------------------------------------------------
def _gradient(w: int, h: int) -> Image.Image:
    top = np.array(OBSIDIAN, dtype=np.float32)
    bottom = np.array(OBSIDIAN_2, dtype=np.float32)
    ramp = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    arr = top[None, None, :] * (1.0 - ramp) + bottom[None, None, :] * ramp
    arr = np.repeat(arr, w, axis=1)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _ornament_corners(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], color: tuple[int, int, int], inset: int) -> None:
    x0, y0, x1, y1 = box
    arm = max(8, inset // 3)
    for cx, cy, dx, dy in (
        (x0 + inset, y0 + inset, 1, 1),
        (x1 - inset, y0 + inset, -1, 1),
        (x0 + inset, y1 - inset, 1, -1),
        (x1 - inset, y1 - inset, -1, -1),
    ):
        draw.line([(cx, cy), (cx + dx * arm, cy)], fill=color, width=max(1, inset // 14))
        draw.line([(cx, cy), (cx, cy + dy * arm)], fill=color, width=max(1, inset // 14))
        r = max(2, inset // 10)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=max(1, inset // 20))


def _crest_motif(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], color: tuple[int, int, int], line_w: int) -> None:
    """Simple heraldic shield used by the crest/icon placeholders."""
    x0, y0, x1, y1 = box
    w = x1 - x0
    h = y1 - y0
    points = [
        (x0 + 0.10 * w, y0 + 0.08 * h),
        (x0 + 0.90 * w, y0 + 0.08 * h),
        (x0 + 0.86 * w, y0 + 0.58 * h),
        (x0 + 0.50 * w, y0 + 0.94 * h),
        (x0 + 0.14 * w, y0 + 0.58 * h),
    ]
    draw.polygon(points, outline=color, width=line_w)
    draw.line(
        [(x0 + 0.50 * w, y0 + 0.14 * h), (x0 + 0.50 * w, y0 + 0.80 * h)],
        fill=color,
        width=line_w,
    )


def _render_placeholder(w: int, h: int, slot: str, compact: bool = False) -> Image.Image:
    img = _gradient(w, h)
    draw = ImageDraw.Draw(img)
    label = SLOT_LABELS.get(slot, slot.replace("_", " ").upper())
    border = max(2, int(min(w, h) * 0.012))
    draw.rectangle([0, 0, w - 1, h - 1], outline=GOLD_DARK, width=border)
    inner = border * 3
    draw.rectangle([inner, inner, w - 1 - inner, h - 1 - inner], outline=GOLD, width=max(1, border // 2))
    _ornament_corners(draw, (0, 0, w - 1, h - 1), GOLD, max(border * 2, 6))

    if compact or h < 90 or w < 220:
        # NSIS header / tiny slots: monogram only.
        _crest_motif(draw, (w * 0.06, h * 0.12, w * 0.34, h * 0.88), GOLD, max(1, border // 2))
        font = _fit_font(draw, "GK", FONT_SERIF_BOLD, int(w * 0.14), int(h * 0.34), 8)
        _centered_text(draw, "GK", font, (int(w * 0.37), 0, int(w * 0.95), int(h * 0.70)), PARCHMENT)
        f2 = _fit_font(draw, label, FONT_SANS_BOLD, int(w * 0.55), int(h * 0.13), 6)
        _centered_text(draw, label, f2, (int(w * 0.37), int(h * 0.62), int(w * 0.95), h - 4), GOLD)
        return img

    # Parchment panel.
    margin_x = max(inner * 3, int(w * 0.055))
    margin_y = max(inner * 3, int(h * 0.07))
    panel = (margin_x, margin_y, w - margin_x, h - margin_y)
    draw.rounded_rectangle(panel, radius=max(6, int(min(w, h) * 0.018)), fill=PARCHMENT, outline=GOLD, width=max(2, border))
    pad = max(8, int(min(w, h) * 0.045))
    inner_panel = (panel[0] + pad, panel[1] + pad, panel[2] - pad, panel[3] - pad)
    draw.rectangle(inner_panel, outline=VERMILION, width=max(1, border // 2))

    # Small brand line.
    brand_font = _fit_font(draw, "FEDOROV", FONT_SANS_BOLD, inner_panel[2] - inner_panel[0] - 2 * pad, int(h * 0.026), 7)
    _centered_text(
        draw,
        "F E D O R O V",
        brand_font,
        (inner_panel[0], inner_panel[1] + pad // 2, inner_panel[2], inner_panel[1] + pad * 2),
        GOLD_DARK,
    )

    # Slot label (big serif).
    label_box = (inner_panel[0] + pad, int(h * 0.30), inner_panel[2] - pad, int(h * 0.58))
    label_font = _fit_font(
        draw,
        label,
        FONT_SERIF_BOLD,
        label_box[2] - label_box[0] - pad,
        int(h * 0.13),
        10,
    )
    _centered_text(draw, label, label_font, label_box, INK)

    # Divider.
    mid_y = int(h * 0.63)
    half = int((inner_panel[2] - inner_panel[0]) * 0.16)
    cx = w // 2
    draw.line([(cx - half, mid_y), (cx + half, mid_y)], fill=VERMILION, width=max(1, border // 2))
    draw.polygon(
        [(cx, mid_y - pad // 3), (cx + pad // 3, mid_y), (cx, mid_y + pad // 3), (cx - pad // 3, mid_y)],
        fill=VERMILION,
    )

    # Slot id caption.
    cap_font = _fit_font(
        draw,
        slot,
        FONT_SANS,
        inner_panel[2] - inner_panel[0] - 2 * pad,
        int(h * 0.032),
        7,
    )
    _centered_text(
        draw,
        slot,
        cap_font,
        (inner_panel[0], int(h * 0.67), inner_panel[2], int(h * 0.75)),
        INK,
    )
    _centered_text(
        draw,
        "PLACEHOLDER",
        _font(FONT_SANS_BOLD, max(7, int(h * 0.022))),
        (inner_panel[0], int(h * 0.76), inner_panel[2], int(h * 0.83)),
        VERMILION,
    )
    _centered_text(
        draw,
        "GLITCH KNIGHT  ·  BY FEDOROV",
        _font(FONT_SERIF, max(7, int(h * 0.022))),
        (inner_panel[0], int(h * 0.84), inner_panel[2], inner_panel[3] - pad // 2),
        GOLD_DARK,
    )
    return img


def _render_crest(size: int, slot: str) -> Image.Image:
    w = h = size
    img = _gradient(w, h)
    draw = ImageDraw.Draw(img)
    border = max(2, int(size * 0.012))
    draw.ellipse([border, border, w - 1 - border, h - 1 - border], outline=GOLD, width=border)
    draw.ellipse(
        [border * 4, border * 4, w - 1 - border * 4, h - 1 - border * 4],
        outline=GOLD_DARK,
        width=max(1, border // 2),
    )
    _crest_motif(draw, (w * 0.20, h * 0.14, w * 0.80, h * 0.80), PARCHMENT, max(2, int(size * 0.012)))
    font = _fit_font(draw, "GK", FONT_SERIF_BOLD, int(size * 0.42), int(size * 0.30), 8)
    _centered_text(draw, "GK", font, (int(w * 0.22), int(h * 0.28), int(w * 0.78), int(h * 0.66)), PARCHMENT)
    f2 = _fit_font(draw, "FEDOROV", FONT_SANS_BOLD, int(size * 0.42), int(size * 0.065), 6)
    _centered_text(draw, "FEDOROV", f2, (int(w * 0.20), int(h * 0.70), int(w * 0.80), int(h * 0.84)), GOLD)
    return img


# ---------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------
def _save_png_limited(img: Image.Image, path: Path, max_kb: int) -> None:
    """Save an optimised PNG, staying under ``max_kb``.

    Only used for the TrueColor RGBA crest/icon slots; photographic banners and
    plates use WebP/JPEG.  Source images for those slots are already TrueColor,
    so no palette quantisation is applied here.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=True)
    if max_kb <= 0 or path.stat().st_size <= max_kb * 1024:
        return

    # Last-resort size reduction for alpha assets: light denoise + palette.
    # This branch is not expected for the M2 crest/icon slots.
    rgb = img.convert("RGBA")
    for colors in (256, 192, 128, 96, 64):
        q = rgb.quantize(colors=colors, method=Image.Quantize.FASTOCTREE)
        q.save(path, format="PNG", optimize=True)
        if path.stat().st_size <= max_kb * 1024:
            return


def _save_webp_limited(
    img: Image.Image,
    path: Path,
    max_kb: int,
    quality_ladder: tuple[int, ...] = (90,),
) -> int:
    """Save a TrueColor RGB WebP, stepping quality down until it fits."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rgb = img.convert("RGB")
    chosen = quality_ladder[-1]
    for quality in quality_ladder:
        rgb.save(path, format="WEBP", quality=quality, method=6)
        chosen = quality
        if max_kb <= 0 or path.stat().st_size <= max_kb * 1024:
            break
    return chosen


def _save_jpeg(img: Image.Image, path: Path, quality: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(path, format="JPEG", quality=quality, optimize=True, progressive=True)


def _save_ico(src: Image.Image, path: Path, sizes: Iterable[int]) -> None:
    """Write a multi-resolution Windows ICO with uncompressed 32-bit BGRA frames.

    Pillow's ICO writer embeds PNG-compressed frames, which NSIS 3.x refuses to
    load for the installer icon.  Writing classic DIB frames (with a full alpha
    channel, i.e. RGBA semantics) keeps both NSIS and Windows happy.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    sizes = sorted(set(sizes))
    base = src.convert("RGBA")
    frames: list[tuple[int, bytes]] = []
    for size in sizes:
        frame = base.resize((size, size), Image.Resampling.LANCZOS)
        arr = np.asarray(frame, dtype=np.uint8)
        bgra = arr[:, :, [2, 1, 0, 3]]
        xor = bgra[::-1].tobytes()  # DIB pixel data is bottom-up
        mask_stride = ((size + 31) // 32) * 4
        and_mask = bytes(mask_stride * size)  # all zero = use alpha channel
        header = struct.pack(
            "<IiiHHIIiiII",
            40,           # biSize
            size,         # biWidth
            size * 2,     # biHeight (XOR + AND)
            1,            # biPlanes
            32,           # biBitCount
            0,            # biCompression = BI_RGB
            size * size * 4,
            0, 0, 0, 0,
        )
        frames.append((size, header + xor + and_mask))

    offset = 6 + 16 * len(frames)
    directory = bytearray(struct.pack("<HHH", 0, 1, len(frames)))
    blobs: list[bytes] = []
    for size, blob in frames:
        dim = 0 if size == 256 else size
        directory += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        blobs.append(blob)
        offset += len(blob)
    path.write_bytes(bytes(directory) + b"".join(blobs))


def _save_bmp24(src: Image.Image, path: Path, size: tuple[int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = _center_cover(_composite(src), size).convert("RGB")
    # Pillow writes uncompressed BI_RGB 24-bit for an RGB image (no alpha, no RLE).
    out.save(path, format="BMP")


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------
def _check_bmp_raw(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 54 or data[:2] != b"BM":
        return {"valid": False, "reason": "missing BM file header"}
    bpp, compression = struct.unpack_from("<HI", data, 28)
    width, height = struct.unpack_from("<ii", data, 18)
    return {
        "valid": bpp == 24 and compression == 0,
        "bits_per_pixel": bpp,
        "compression": compression,
        "pixel_size": (width, abs(height)),
    }


def verify_web(spec: WebSpec, path: Path) -> list[dict]:
    checks: list[dict] = []
    with Image.open(path) as im:
        size = im.size
        mode = im.mode
        fmt = im.format
    checks.append({
        "name": "dimensions",
        "expected": [spec.width, spec.height],
        "actual": list(size),
        "pass": size == (spec.width, spec.height),
    })
    if spec.keep_alpha:
        checks.append({
            "name": "rgba",
            "expected": "RGBA",
            "actual": mode,
            "pass": mode in ("RGBA", "LA"),
        })
    else:
        checks.append({
            "name": "truecolor_rgb",
            "expected": "RGB",
            "actual": mode,
            "pass": mode == "RGB",
        })
        checks.append({
            "name": "format",
            "expected": spec.fmt,
            "actual": fmt,
            "pass": fmt == spec.fmt,
        })
    kb = path.stat().st_size / 1024
    if spec.max_kb:
        checks.append({
            "name": "weight_kb",
            "expected_max": spec.max_kb,
            "actual": round(kb, 1),
            "pass": kb <= spec.max_kb,
        })
    return checks


def verify_plate(spec: PlateSpec, path: Path, expected_height: int) -> list[dict]:
    checks: list[dict] = []
    with Image.open(path) as im:
        size = im.size
        mode = im.mode
        fmt = im.format
    checks.append({
        "name": "width",
        "expected": spec.width,
        "actual": size[0],
        "pass": size[0] == spec.width,
    })
    checks.append({
        "name": "aspect_height",
        "expected": expected_height,
        "actual": size[1],
        "pass": abs(size[1] - expected_height) <= 1,
    })
    checks.append({
        "name": "truecolor_rgb",
        "expected": "RGB",
        "actual": mode,
        "pass": mode == "RGB",
    })
    checks.append({
        "name": "format",
        "expected": "WEBP",
        "actual": fmt,
        "pass": fmt == "WEBP",
    })
    kb = path.stat().st_size / 1024
    checks.append({
        "name": "weight_kb",
        "expected_max": spec.max_kb,
        "actual": round(kb, 1),
        "pass": kb <= spec.max_kb,
    })
    return checks


def verify_ico(spec: IconSpec, path: Path) -> list[dict]:
    checks: list[dict] = []
    with Image.open(path) as im:
        sizes = sorted(im.ico.sizes())  # type: ignore[attr-defined]
        frames_ok = True
        for s in sizes:
            frame = im.ico.getimage(s)  # type: ignore[attr-defined]
            frames_ok = frames_ok and frame.mode == "RGBA" and frame.size == s
    expected = [(s, s) for s in spec.ico_sizes]
    checks.append({
        "name": "ico_layers",
        "expected": expected,
        "actual": sizes,
        "pass": sizes == expected,
    })
    checks.append({
        "name": "ico_frames_rgba",
        "expected": True,
        "actual": frames_ok,
        "pass": frames_ok,
    })
    with Image.open(spec.png_out) as png:
        checks.append({
            "name": "preview_png",
            "expected": [spec.png_size, spec.png_size],
            "actual": list(png.size),
            "pass": png.size == (spec.png_size, spec.png_size) and png.mode == "RGBA",
        })
    return checks


def verify_bmp(spec: BmpSpec, path: Path) -> list[dict]:
    checks: list[dict] = []
    raw = _check_bmp_raw(path)
    with Image.open(path) as im:
        mode = im.mode
        size = im.size
    checks.append({
        "name": "dimensions",
        "expected": [spec.width, spec.height],
        "actual": list(size),
        "pass": size == (spec.width, spec.height),
    })
    checks.append({
        "name": "mode_rgb24",
        "expected": "RGB / 24bpp BI_RGB",
        "actual": f"{mode} / {raw.get('bits_per_pixel')}bpp comp={raw.get('compression')}",
        "pass": mode == "RGB" and raw.get("valid", False),
    })
    return checks


def check_markdown_links(readme: Path) -> list[dict]:
    """Verify that every relative image/link target in README exists."""
    if not readme.is_file():
        return []

    text = readme.read_text(encoding="utf-8")
    targets = set()
    # Markdown images/links (skip anchors, URLs, mailto, code-ish data URIs).
    for m in re.finditer(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", text):
        t = m.group(1).strip()
        if not t or t.startswith(("#", "http://", "https://", "mailto:", "data:")):
            continue
        t = t.split("#", 1)[0]
        if t:
            targets.add(t)
    # HTML src/href attributes.
    for m in re.finditer(r'(?:src|href)="([^"]+)"', text):
        t = m.group(1).strip()
        if t.startswith(("http://", "https://", "#", "mailto:", "data:")):
            continue
        t = t.split("#", 1)[0]
        if t:
            targets.add(t)
    results = []
    for t in sorted(targets):
        p = (readme.parent / t).resolve()
        results.append({"target": t, "exists": p.exists()})
    return results


def check_readme_hygiene(readme: Path) -> dict:
    """M2 guards: no Mermaid block, no reference to the M1 indexed PNGs."""
    result = {
        "readme_exists": readme.is_file(),
        "mermaid_block_present": False,
        "stale_png_references": [],
        "pass": True,
    }
    if not readme.is_file():
        result["pass"] = False
        return result
    text = readme.read_text(encoding="utf-8")
    result["mermaid_block_present"] = bool(re.search(r"^\s*```mermaid\b", text, re.MULTILINE))
    stale = sorted(
        name for name in STALE_M1_PNGS
        if re.search(r"docs/images/" + re.escape(name), text)
    )
    result["stale_png_references"] = stale
    result["pass"] = not result["mermaid_block_present"] and not stale
    return result


def check_stale_pngs(images_dir: Path) -> list[str]:
    if not images_dir.is_dir():
        return []
    return sorted(name for name in STALE_M1_PNGS if (images_dir / name).exists())


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------
def run(root: Path, only: set[str] | None, force_placeholder: bool) -> dict:
    media_dir = root / "user" / "media"
    images_dir = root / "docs" / "images"
    report: dict = {
        "iteration": "M2",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "root": str(root),
        "media_source_dir": str(media_dir),
        "assets": [],
        "plates": [],
        "link_check": [],
        "hygiene": {},
        "stale_png_remaining": [],
        "summary": {},
    }

    any_failed = False

    def wanted(slot: str) -> bool:
        return only is None or slot in only

    def produce(
        slot: str,
        size: tuple[int, int] | None,
        keep_alpha: bool = False,
        crest: bool = False,
        source_name: str | None = None,
    ) -> tuple[Image.Image, str, Path | None]:
        src = None if force_placeholder else _find_source(media_dir, slot, source_name)
        if src is not None:
            return _load_rgba(src), "SOURCE_REAL", src
        if crest and size:
            return _render_crest(max(size), slot).convert("RGBA"), "PLACEHOLDER", None
        if size:
            return _render_placeholder(size[0], size[1], slot).convert("RGBA"), "PLACEHOLDER", None
        raise ValueError(f"slot {slot} has no default size")

    def entry_base(slot: str, status: str, src: Path | None) -> dict:
        source_meta = _inspect(src) if src is not None else None
        return {
            "slot": slot,
            "status": status,
            "source": str(src.relative_to(root)) if src is not None else None,
            "source_md5": _md5(src) if src is not None else None,
            "source_format": source_meta["format"] if source_meta else None,
            "source_size": source_meta["size"] if source_meta else None,
            "source_mode": source_meta["mode"] if source_meta else None,
        }

    # ---- Web slots (TrueColor WebP / JPEG / RGBA PNG) ---------------------
    for spec in WEB_SPECS:
        if not wanted(spec.slot):
            continue
        img, status, src = produce(
            spec.slot,
            (spec.width, spec.height),
            keep_alpha=spec.keep_alpha,
            crest=(spec.slot == "brand_crest"),
            source_name=spec.source_name,
        )
        if status == "SOURCE_REAL":
            prepared = _center_cover(img, (spec.width, spec.height))
        else:
            prepared = img.resize((spec.width, spec.height), Image.Resampling.LANCZOS)
        if spec.keep_alpha:
            prepared = prepared.convert("RGBA")
        else:
            prepared = _composite(prepared)
        out = root / spec.out
        if spec.fmt == "WEBP":
            _save_webp_limited(prepared, out, spec.max_kb, (spec.quality,))
        elif spec.fmt == "JPEG":
            _save_jpeg(prepared, out, spec.quality)
        else:
            _save_png_limited(prepared, out, spec.max_kb)
        checks = verify_web(spec, out)
        ok = all(c["pass"] for c in checks)
        any_failed = any_failed or not ok
        # Remove obsolete M1 PNG duplicates only after a successful write.
        removed: list[str] = []
        for stale in spec.stale:
            stale_path = root / stale
            if stale_path.exists():
                stale_path.unlink()
                removed.append(stale)
        entry = entry_base(spec.slot, status, src)
        entry.update({
            "target": spec.out,
            "target_format": _inspect(out)["format"],
            "target_size": _inspect(out)["size"],
            "target_mode": _inspect(out)["mode"],
            "kb": round(out.stat().st_size / 1024, 1),
            "removed": removed,
            "checks": checks,
            "pass": ok,
        })
        report["assets"].append(entry)

    # ---- Medieval schematic plates (Plates I–V) --------------------------
    for spec in PLATE_SPECS:
        if not wanted(spec.slot):
            continue
        img, status, src = produce(
            spec.slot,
            spec.placeholder_size,
            source_name=spec.source_name,
        )
        if status == "SOURCE_REAL":
            prepared = _resize_to_width(img, spec.width)
            expected_height = prepared.size[1]
        else:
            prepared = img.resize(spec.placeholder_size, Image.Resampling.LANCZOS)
            expected_height = spec.placeholder_size[1]
        prepared = _composite(prepared)
        out = root / spec.out
        chosen_quality = _save_webp_limited(
            prepared, out, spec.max_kb, spec.quality_ladder
        )
        checks = verify_plate(spec, out, expected_height)
        ok = all(c["pass"] for c in checks)
        any_failed = any_failed or not ok
        meta = _inspect(out)
        entry = entry_base(spec.slot, status, src)
        entry.update({
            "target": spec.out,
            "target_format": meta["format"],
            "target_size": meta["size"],
            "target_mode": meta["mode"],
            "webp_quality": chosen_quality,
            "kb": round(out.stat().st_size / 1024, 1),
            "checks": checks,
            "pass": ok,
        })
        report["plates"].append(entry)

    # ---- App icon --------------------------------------------------------
    if wanted(ICON_SPEC.slot):
        img, status, src = produce(
            ICON_SPEC.slot, (ICON_SPEC.png_size, ICON_SPEC.png_size), keep_alpha=True, crest=True
        )
        if status == "SOURCE_REAL":
            icon_src = _center_cover(img, (max(ICON_SPEC.ico_sizes),) * 2)
        else:
            icon_src = img
        ico_out = root / ICON_SPEC.ico_out
        png_out = root / ICON_SPEC.png_out
        _save_ico(icon_src, ico_out, ICON_SPEC.ico_sizes)
        _save_png_limited(icon_src.resize((ICON_SPEC.png_size,) * 2, Image.Resampling.LANCZOS), png_out, 0)
        checks = verify_ico(ICON_SPEC, ico_out)
        ok = all(c["pass"] for c in checks)
        any_failed = any_failed or not ok
        entry = entry_base(ICON_SPEC.slot, status, src)
        entry.update({
            "target": ICON_SPEC.ico_out,
            "target_format": _inspect(ico_out)["format"],
            "target_size": _inspect(ico_out)["size"],
            "target_mode": _inspect(ico_out)["mode"],
            "kb": round(ico_out.stat().st_size / 1024, 1),
            "checks": checks,
            "pass": ok,
        })
        report["assets"].append(entry)

    # ---- NSIS bitmaps ----------------------------------------------------
    for spec in BMP_SPECS:
        if not wanted(spec.slot):
            continue
        img, status, src = produce(spec.slot, (spec.width, spec.height))
        if status == "SOURCE_REAL":
            prepared = _center_cover(img, (spec.width, spec.height))
        else:
            prepared = img.resize((spec.width, spec.height), Image.Resampling.LANCZOS)
        out = root / spec.out
        _save_bmp24(prepared, out, (spec.width, spec.height))
        checks = verify_bmp(spec, out)
        ok = all(c["pass"] for c in checks)
        any_failed = any_failed or not ok
        entry = entry_base(spec.slot, status, src)
        entry.update({
            "target": spec.out,
            "target_format": _inspect(out)["format"],
            "target_size": _inspect(out)["size"],
            "target_mode": _inspect(out)["mode"],
            "kb": round(out.stat().st_size / 1024, 1),
            "checks": checks,
            "pass": ok,
        })
        report["assets"].append(entry)

    # ---- README audits ---------------------------------------------------
    readme = root / "README.md"
    report["link_check"] = check_markdown_links(readme)
    links_ok = all(item["exists"] for item in report["link_check"])
    report["hygiene"] = check_readme_hygiene(readme)
    report["stale_png_remaining"] = check_stale_pngs(images_dir)
    stale_ok = not report["stale_png_remaining"]

    all_entries = report["assets"] + report["plates"]
    plates_ok = all(p["status"] == "SOURCE_REAL" and p["pass"] for p in report["plates"])
    report["summary"] = {
        "assets_total": len(all_entries),
        "source_real": sum(1 for a in all_entries if a["status"] == "SOURCE_REAL"),
        "placeholders": sum(1 for a in all_entries if a["status"] == "PLACEHOLDER"),
        "assets_failed": sum(1 for a in all_entries if not a["pass"]),
        "plates_total": len(report["plates"]),
        "plates_source_real": sum(1 for p in report["plates"] if p["status"] == "SOURCE_REAL"),
        "plates_pass": plates_ok,
        "readme_links_total": len(report["link_check"]),
        "readme_links_missing": sum(1 for item in report["link_check"] if not item["exists"]),
        "mermaid_block_present": report["hygiene"].get("mermaid_block_present", False),
        "hygiene_pass": report["hygiene"].get("pass", False),
        "stale_png_remaining": len(report["stale_png_remaining"]),
        "pass": not any_failed and links_ok and plates_ok and report["hygiene"].get("pass", False) and stale_ok,
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build Glitch Knight release media assets.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Repository root (defaults to two levels above this script).",
    )
    parser.add_argument("--only", action="append", default=None, help="Process only the given slot (repeatable).")
    parser.add_argument("--force-placeholder", action="store_true", help="Ignore real sources; render placeholders.")
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="JSON report path (default: <root>/docs/reports/media_M2_assets.json).",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    only = set(args.only) if args.only else None
    report = run(root, only, args.force_placeholder)

    json_out = args.json_out or (root / "docs/reports/media_M2_assets.json")
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for asset in report["assets"] + report["plates"]:
        state = "PASS" if asset["pass"] else "FAIL"
        print(f"[{state}] {asset['slot']:<26} {asset['status']:<13} -> {asset['target']} "
              f"({asset['kb']:.1f} KB, {asset['target_mode']})")
        if asset.get("source"):
            print(f"        source: {asset['source']}  md5={asset.get('source_md5')}")
        for check in asset["checks"]:
            if not check["pass"]:
                print(f"        ! {check['name']}: expected={check.get('expected', check.get('expected_max'))} actual={check.get('actual')}")

    missing_links = [x for x in report["link_check"] if not x["exists"]]
    if missing_links:
        print(f"[FAIL] README links missing: {len(missing_links)}")
        for item in missing_links:
            print(f"        ! {item['target']}")
    elif report["link_check"]:
        print(f"[PASS] README relative links: {len(report['link_check'])}")

    hygiene = report["hygiene"]
    print(f"[{'PASS' if hygiene.get('pass') else 'FAIL'}] README Mermaid block present: "
          f"{hygiene.get('mermaid_block_present')}")
    stale = report["stale_png_remaining"]
    print(f"[{'PASS' if not stale else 'FAIL'}] Dead M1 PNGs in docs/images: {len(stale)}")
    if stale:
        for name in stale:
            print(f"        ! {name}")

    summary = report["summary"]
    print(
        f"\nSummary: {summary['assets_total']} assets | "
        f"SOURCE_REAL={summary['source_real']} PLACEHOLDER={summary['placeholders']} | "
        f"plates={summary['plates_source_real']}/{summary['plates_total']} | "
        f"failed={summary['assets_failed']} | JSON={json_out}"
    )
    print(f"Overall: {'PASS' if summary['pass'] else 'FAIL'}")
    return 0 if summary["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
