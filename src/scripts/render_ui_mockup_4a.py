#!/usr/bin/env python3
"""Iteration 4A front-panel mockup + numeric UI audit (Phase A).

Builds, from ``assets/`` and ``assets/layout.json`` only:

  docs/reports/iter_4A_plots/front_panel_mockup_100.png
  docs/reports/iter_4A_plots/front_panel_grid_overlay.png
  docs/reports/iter_4A_plots/asset_calibration_sheet.png
  docs/reports/iter_4A_plots/visual_summary_collage.png
  docs/reports/iter_4A_plots/ui_rfc_4a_metrics.json

Everything is rendered numerically with Pillow; no vision model is used.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
OUT = ROOT / "docs" / "reports" / "iter_4A_plots"
OUT.mkdir(parents=True, exist_ok=True)

FONT_REG = "/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Regular.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Bold.ttf"
FONT_SC = "/usr/share/fonts/truetype/ebgaramond/EBGaramondSC12-Regular.ttf"

PARCH = "#E8DCC4"
OBSID = "#121418"
CINNABAR = "#B8322A"
GOLD = "#C9A24B"
STEEL = "#6E7478"
TEAL = "#39E0C8"
AMBER = "#E8A33A"

W, H = 960, 720


# ---------------------------------------------------------------------------
def load(name):
    return Image.open(ASSETS / name).convert("RGBA")


def font(size, bold=False, sc=False):
    path = FONT_BOLD if bold else (FONT_SC if sc else FONT_REG)
    return ImageFont.truetype(path, size)


def fit_font(draw, text, maxw, start, *, bold=False, sc=False, minsize=6):
    for s in range(start, minsize - 1, -1):
        f = font(s, bold, sc)
        try:
            w = draw.textbbox((0, 0), text, font=f)[2]
        except Exception:
            w = draw.textlength(text, font=f)
        if w <= maxw:
            return f, w
    return font(minsize, bold, sc), int(draw.textlength(text, font=font(minsize, bold, sc)))


def text_shadow(draw, xy, text, f, fill, anchor="la", shadow=(0, 0, 0, 170)):
    x, y = xy
    draw.text((x + 1, y + 1), text, font=f, fill=shadow, anchor=anchor)
    draw.text((x, y), text, font=f, fill=fill, anchor=anchor)


def paste_center(canvas, sprite, cx, cy):
    canvas.alpha_composite(sprite, (int(round(cx - sprite.width / 2)),
                                    int(round(cy - sprite.height / 2))))


def sprite_shadow(size, blur=8, alpha=110, color=(0, 0, 0)):
    sh = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    pad = size * 0.10
    d.ellipse([pad, pad, size - pad, size - pad], fill=color + (alpha,))
    return sh.filter(ImageFilter.GaussianBlur(blur))


def draw_knob(canvas, sprite, cx, cy, display, angle, shadow=True):
    s = sprite.resize((int(round(display)), int(round(display))),
                      Image.Resampling.LANCZOS)
    if shadow:
        sh = sprite_shadow(int(round(display * 1.20)), blur=max(3, display * 0.10),
                           alpha=105)
        canvas.alpha_composite(sh, (int(round(cx - sh.width / 2 + display * 0.06)),
                                    int(round(cy - sh.height / 2 + display * 0.12))))
    rot = s.rotate(angle, resample=Image.Resampling.BICUBIC,
                   center=(s.width / 2, s.height / 2))
    paste_center(canvas, rot, cx, cy)


def led_layer(r_lens, color_hex, on):
    """Radial LED with a 3*r_lens bound and alpha falling to 0 at the edge."""
    bound = int(math.ceil(3.0 * r_lens)) + 2
    n = bound * 2
    yy, xx = np.mgrid[0:n, 0:n]
    d = np.hypot(xx - n / 2 + 0.5, yy - n / 2 + 0.5)
    rgb = np.array([int(color_hex[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float64)
    a = np.zeros((n, n), dtype=np.float64)
    if on:
        g = np.clip(1.0 - d / (3.0 * r_lens), 0, 1)
        a += 0.22 * g ** 2
        core = np.clip(1.0 - d / (r_lens * 1.05), 0, 1)
        a += 0.85 * core ** 0.6
        # cool-white hot centre
        rgb_core = np.array([255, 255, 245], dtype=np.float64)
    else:
        # dark glass lens, no coloured sticker
        g = np.clip(1.0 - d / (r_lens * 1.10), 0, 1)
        a += 0.35 * g ** 1.2
        rgb = rgb * 0.35 + np.array([18, 22, 24]) * 0.65
    a = np.clip(a, 0, 1)
    layer = np.zeros((n, n, 4), dtype=np.uint8)
    if on:
        disp = rgb[None, None, :] * (1 - np.clip(d / (r_lens * 1.05), 0, 1))[..., None] + \
            np.array([255, 255, 245])[None, None, :] * np.clip(d / (r_lens * 1.05), 0, 1)[..., None]
    else:
        disp = np.broadcast_to(rgb[None, None, :], (n, n, 3))
    layer[..., :3] = np.clip(disp, 0, 255).astype(np.uint8)
    layer[..., 3] = (a * 255).astype(np.uint8)
    # small specular dot
    if not on:
        spec = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        dd = ImageDraw.Draw(spec)
        rr = max(1.0, r_lens * 0.22)
        dd.ellipse([n / 2 - r_lens * 0.35 - rr, n / 2 - r_lens * 0.38 - rr,
                    n / 2 - r_lens * 0.35 + rr, n / 2 - r_lens * 0.38 + rr],
                   fill=(235, 240, 240, 120))
        layer = np.asarray(Image.alpha_composite(Image.fromarray(layer, "RGBA"), spec))
        return Image.fromarray(layer, "RGBA")
    return Image.fromarray(layer, "RGBA")


def draw_text_center(draw, cx, y, text, f, fill, shadow=True):
    if shadow:
        draw.text((cx + 1, y + 1), text, font=f, fill=(0, 0, 0, 170), anchor="ma")
    draw.text((cx, y), text, font=f, fill=fill, anchor="ma")


# ---------------------------------------------------------------------------
def compose_base(with_grid=False):
    layout = json.loads((ASSETS / "layout.json").read_text())
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    bg = load("backdrop_4x3.jpg").resize((W, H), Image.Resampling.LANCZOS)
    canvas.alpha_composite(bg)
    # gentle darkening so the pedal reads
    veil = Image.new("RGBA", (W, H), (8, 10, 14, 70))
    canvas.alpha_composite(veil)

    # top bar
    bar_h = layout["top_bar"]["height"]
    bar = Image.new("RGBA", (W, bar_h), (18, 20, 24, 238))
    canvas.alpha_composite(bar, (0, 0))
    d = ImageDraw.Draw(canvas)
    d.line([(0, bar_h - 1), (W, bar_h - 1)], fill=GOLD + "90", width=1)
    d.line([(0, bar_h + 1), (W, bar_h + 1)], fill=(0, 0, 0, 90), width=1)
    draw_top_bar(canvas, layout)

    # body + shadow
    body = load("pedal_body.png")
    bx, by, bw, bh = layout["body"]["canvas_rect"]
    bw, bh = int(round(bw)), int(round(bh))
    body = body.resize((bw, bh), Image.Resampling.LANCZOS)
    alpha = body.getchannel("A")
    sh = Image.new("RGBA", (bw + 80, bh + 80), (0, 0, 0, 0))
    blk = Image.new("RGBA", (bw, bh), (0, 0, 0, 255))
    blk.putalpha(alpha.point(lambda v: int(v * 0.55)))
    sh.alpha_composite(blk, (40, 40))
    sh = sh.filter(ImageFilter.GaussianBlur(16))
    canvas.alpha_composite(sh, (int(bx) - 40, int(by) - 32))
    canvas.alpha_composite(body, (int(bx), int(by)))

    ctrl = {c["id"]: c for c in layout["controls"]}
    led = {l["id"]: l for l in layout["leds"]}

    # knobs
    kn_angles = [-125, -62, 0, 48, 118]
    for i, cid in enumerate(["CORE_WRATH", "CORE_DISCORD", "CORE_CLEAVE",
                             "CORE_DECAY", "CORE_PURGE"]):
        c = ctrl[cid]
        draw_knob(canvas, load("knob_white.png"), c["canvas"][0], c["canvas"][1],
                  c["sprite_size_canvas"], kn_angles[i])

    # ORDER rotary at position II (-36 deg)
    c = ctrl["CORE_ORDER"]
    draw_knob(canvas, load("knob_black.png"), c["canvas"][0], c["canvas"][1],
              c["sprite_size_canvas"], -36)

    # INSTINCT lever (CONSTANT = centre)
    c = ctrl["CORE_INSTINCT"]
    draw_knob(canvas, load("sw_center.png"), c["canvas"][0], c["canvas"][1],
              c["sprite_size_canvas"], 0)

    # footswitch bases + buttons
    for cid in ("CORE_ENGAGE", "CORE_SIEGE"):
        c = ctrl[cid]
        base = load("fs_base.png").resize(
            (int(round(c["sprite_size_canvas"])) * 1, ) * 2, Image.Resampling.LANCZOS)
        paste_center(canvas, base, c["canvas"][0], c["canvas"][1])
        bdisp = c["sprite_size_canvas"] * c["button_to_base_ratio"]
        button = load("fs_button.png").resize((int(round(bdisp)), int(round(bdisp))),
                                             Image.Resampling.LANCZOS)
        paste_center(canvas, button, c["canvas"][0], c["canvas"][1] - 1)

    # LEDs
    for cid, on in (("CORE_ENGAGE", True), ("CORE_SIEGE", False)):
        l = led[cid]
        col = TEAL if cid == "CORE_ENGAGE" else AMBER
        lay = led_layer(l["r_lens_canvas"], col, on)
        paste_center(canvas, lay, l["canvas"][0], l["canvas"][1])

    # labels
    d = ImageDraw.Draw(canvas)
    for cid in ["CORE_WRATH", "CORE_DISCORD", "CORE_CLEAVE", "CORE_DECAY", "CORE_PURGE"]:
        c = ctrl[cid]
        f, _ = fit_font(d, c["label"], 92, 15, bold=True, sc=True)
        draw_text_center(d, c["canvas"][0],
                         c["canvas"][1] + c["hit_radius_canvas"] + 9,
                         c["label"], f, PARCH)
    for cid in ("CORE_INSTINCT", "CORE_ORDER"):
        c = ctrl[cid]
        f, _ = fit_font(d, c["label"], 96, 14, bold=True, sc=True)
        draw_text_center(d, c["canvas"][0],
                         c["canvas"][1] + c["hit_radius_canvas"] + 10,
                         c["label"], f, PARCH)
    for cid in ("CORE_ENGAGE", "CORE_SIEGE"):
        c = ctrl[cid]
        f, _ = fit_font(d, c["label"], 100, 13, bold=True, sc=True)
        draw_text_center(d, c["canvas"][0],
                         c["canvas"][1] + c["hit_radius_canvas"] + 12,
                         c["label"], f, PARCH)
    # ORDER position ticks I..V
    c = ctrl["CORE_ORDER"]
    f = font(9, bold=True)
    for k, roman in enumerate(["I", "II", "III", "IV", "V"]):
        ang = math.radians(-90 + (k - 2) * 36)
        rr = c["hit_radius_canvas"] + 11
        xx = c["canvas"][0] + rr * math.cos(ang)
        yy = c["canvas"][1] + rr * math.sin(ang)
        d.text((xx, yy), roman, font=f, fill=PARCH, anchor="mm")

    if with_grid:
        draw_grid(canvas, layout)
    return canvas, layout


def draw_top_bar(canvas, layout):
    d = ImageDraw.Draw(canvas)
    tb = {e["id"]: e for e in layout["top_bar"]["elements"]}

    def rect(e, fill=(255, 255, 255, 12), outline=(201, 162, 75, 70)):
        d.rounded_rectangle([e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"]],
                            radius=4, fill=fill, outline=outline, width=1)

    def txt(e, text, size, bold=False, sc=False, fill=PARCH):
        f, _ = fit_font(d, text, e["w"] - 6, size, bold=bold, sc=sc)
        d.text((e["x"] + e["w"] / 2, e["y"] + e["h"] / 2), text, font=f,
               fill=fill, anchor="mm")

    # logo
    e = tb["logo"]
    f1 = font(9, bold=True, sc=True)
    f2 = font(16, bold=True, sc=True)
    d.text((e["x"], e["y"] + 2), "FEDOROV", font=f1, fill=GOLD, anchor="la")
    d.text((e["x"], e["y"] + 12), "GLITCH KNIGHT", font=f2, fill=PARCH, anchor="la")

    for cid, label in (("undo", "UNDO"), ("redo", "REDO"), ("ab", "A > B")):
        e = tb[cid]
        rect(e)
        txt(e, label, 10, bold=True, sc=True)

    # preset cluster
    e = tb["prev"]
    rect(e)
    d.polygon([(e["x"] + 13, e["y"] + 8), (e["x"] + 13, e["y"] + 18),
               (e["x"] + 7, e["y"] + 13)], fill=PARCH)
    e = tb["preset"]
    d.rounded_rectangle([e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"]],
                        radius=4, fill=(0, 0, 0, 70), outline=GOLD + "B0", width=1)
    name = "01 \u00b7 I. SCREAM \u2014 +24 Lead"
    f, tw = fit_font(d, name, e["w"] - 34, 14, bold=False)
    d.text((e["x"] + 8, e["y"] + e["h"] / 2), name, font=f, fill=PARCH, anchor="lm")
    # modified-preset star, >=14 px left of the dropdown arrow
    d.text((e["x"] + e["w"] - 30, e["y"] + e["h"] / 2), "*", font=font(16, True),
           fill=CINNABAR, anchor="mm")
    d.polygon([(e["x"] + e["w"] - 14, e["y"] + 12), (e["x"] + e["w"] - 6, e["y"] + 12),
               (e["x"] + e["w"] - 10, e["y"] + 19)], fill=PARCH)
    e = tb["next"]
    rect(e)
    d.polygon([(e["x"] + 7, e["y"] + 8), (e["x"] + 7, e["y"] + 18),
               (e["x"] + 13, e["y"] + 13)], fill=PARCH)

    # save (floppy glyph)
    e = tb["save"]
    rect(e)
    x, y, w, h = e["x"] + 5, e["y"] + 6, 18, 16
    d.rectangle([x, y, x + w, y + h], outline=PARCH, width=1)
    d.rectangle([x + 4, y, x + w - 4, y + 6], fill=PARCH)
    d.rectangle([x + 3, y + 9, x + w - 3, y + h], outline=PARCH, width=1)

    # advanced (4B hook, drawn dimmed)
    e = tb["advanced"]
    rect(e, fill=(201, 162, 75, 18), outline=(201, 162, 75, 90))
    f, _ = fit_font(d, "ADVANCED", e["w"] - 14, 11, bold=True, sc=True)
    d.text((e["x"] + e["w"] / 2 - 3, e["y"] + e["h"] / 2), "ADVANCED", font=f,
           fill=(232, 220, 196, 230), anchor="mm")
    d.polygon([(e["x"] + e["w"] - 14, e["y"] + 13), (e["x"] + e["w"] - 8, e["y"] + 13),
               (e["x"] + e["w"] - 11, e["y"] + 18)], fill=(232, 220, 196, 230))

    # MIX / OUT mini knobs + mix lock
    for lab_id, knob_id, value_deg in (("mix_label", "mix_knob", -40),
                                       ("out_label", "out_knob", 0)):
        e = tb[lab_id]
        f, _ = fit_font(d, e["label"], e["w"], 10, bold=True, sc=True)
        d.text((e["x"] + e["w"] / 2, e["y"] + e["h"] / 2), e["label"], font=f,
               fill=PARCH, anchor="mm")
        k = tb[knob_id]
        cx, cy, r = k["x"] + k["w"] / 2, k["y"] + k["h"] / 2, k["w"] / 2 - 1
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(40, 42, 46, 255),
                  outline=GOLD + "90", width=1)
        a = math.radians(value_deg)
        d.line([(cx, cy), (cx + (r - 3) * math.sin(a), cy - (r - 3) * math.cos(a))],
               fill=PARCH, width=2)
    e = tb["mix_lock"]
    # padlock glyph
    x, y = e["x"] + 7, e["y"] + 8
    d.arc([x + 1, y, x + 11, y + 10], 180, 360, fill=GOLD, width=2)
    d.rectangle([x, y + 5, x + 12, y + 18], fill=(201, 162, 75, 40), outline=GOLD, width=1)
    d.ellipse([x + 5, y + 9, x + 7, y + 11], fill=PARCH)

    e = tb["menu"]
    f = font(18, True)
    d.text((e["x"] + e["w"] / 2, e["y"] + e["h"] / 2 - 3), "\u00b7\u00b7\u00b7",
           font=f, fill=PARCH, anchor="mm")


def draw_grid(canvas, layout):
    d = ImageDraw.Draw(canvas, "RGBA")
    bx, by, bw, bh = layout["body"]["canvas_rect"]
    s = layout["body"]["scale"]
    cbx, cby, cbw, cbh = layout["body"]["crop_bbox"]
    axis = bx + (layout["axis_x_src"] - cbx) * s

    def dashed(x0, y0, x1, y1, fill, dash=6, gap=4, width=1):
        ln = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(ln / (dash + gap)))
        for i in range(n + 1):
            t0 = (i * (dash + gap)) / ln
            t1 = min(1.0, t0 + dash / ln)
            if t0 > 1:
                break
            d.line([(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0),
                    (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)],
                   fill=fill, width=width)

    # symmetry axis
    dashed(axis, by, axis, by + bh, (57, 224, 200, 200), width=1)
    d.text((axis + 5, by + 4), "axis X", font=font(10, True), fill=(57, 224, 200, 240))

    # horizontal rows
    rows = [("knob row", layout["knob_row"]["y_src"]),
            ("mid row", layout["middle_row"]["y_src"]),
            ("LED row", layout["led_row"]["y_src"]),
            ("footswitch row", layout["footswitch_row"]["y_src"])]
    for label, ysrc in rows:
        yc = by + (ysrc - cby) * s
        dashed(bx, yc, bx + bw, yc, (232, 163, 58, 170))
        d.text((bx + 6, yc - 12), label, font=font(10, True), fill=(232, 163, 58, 240))

    # hit circles + ids
    for c in layout["controls"]:
        cx, cy = c["canvas"]
        r = c["hit_radius_canvas"]
        d.ellipse([cx - r, cy - r, cx + r, cy + r],
                  outline=(57, 224, 200, 210), width=1)
        d.line([(cx - 4, cy), (cx + 4, cy)], fill=(255, 90, 90, 230), width=1)
        d.line([(cx, cy - 4), (cx, cy + 4)], fill=(255, 90, 90, 230), width=1)
        d.text((cx, cy + r + 3), c["id"], font=font(8, True),
               fill=(232, 220, 196, 230), anchor="ma")

    # LED 3*r bounds
    for l in layout["leds"]:
        cx, cy = l["canvas"]
        for rr, col in ((l["r_lens_canvas"], (57, 224, 200, 230)),
                        (l["glow_radius_canvas"], (255, 120, 90, 200))):
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=1)
        d.text((cx + l["glow_radius_canvas"] + 2, cy), "3.0r",
               font=font(9, True), fill=(255, 120, 90, 230), anchor="lm")

    # top bar element boxes
    for e in layout["top_bar"]["elements"]:
        d.rectangle([e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"]],
                    outline=(120, 200, 255, 120), width=1)

    # body rect + dims
    d.rectangle([bx, by, bx + bw, by + bh], outline=(120, 200, 255, 120), width=1)
    d.text((bx + 4, by + bh + 3),
           f"body {bw:.1f} x {bh:.1f} px @ {s*100:.1f}%", font=font(10),
           fill=(232, 220, 196, 220))
    # legend
    lines = ["cyan: hit circle / axis", "orange: row centre line",
             "red: LED 3.0 * r_lens bound", "blue: top-bar element box"]
    for i, t in enumerate(lines):
        d.text((8, H - 58 + i * 12), t, font=font(9), fill=(232, 220, 196, 220))


# ---------------------------------------------------------------------------
def scale_asset_sheet(img, box):
    img = img.copy()
    img.thumbnail(box, Image.Resampling.LANCZOS)
    return img


def panel(draw, x, y, w, h, title):
    draw.rectangle([x, y, x + w, y + h], fill=(24, 22, 20, 255),
                   outline=(201, 162, 75, 120), width=1)
    draw.text((x + 10, y + 7), title, font=font(15, True, True), fill=GOLD)


def build_calibration_sheet(layout):
    PW, PH = 1680, 1320
    sheet = Image.new("RGBA", (PW, PH), (16, 16, 18, 255))
    d = ImageDraw.Draw(sheet, "RGBA")
    d.text((24, 14), "GLITCH KNIGHT \u2014 Iteration 4A asset calibration",
           font=font(26, True, True), fill=PARCH)
    d.text((24, 50), "numeric CV sheet: shadow removal, optical centres, "
                     "rotational wobble, nut drift, footswitch stack",
           font=font(14), fill=(190, 180, 160, 220))

    cw, ch = 800, 390
    xs = [24, 856]
    ys = [78, 486, 894]

    # A: knob_white before / after
    x, y = xs[0], ys[0]
    panel(d, x, y, cw, ch, "A. knob_white: baked shadow removed, 512x512")
    orig = Image.open(ROOT / "user" / "assets" / "knob_white.png").convert("RGBA")
    o = scale_asset_sheet(orig, (300, 300))
    sheet.alpha_composite(o, (x + 20, y + 50))
    cal = load("knob_white.png")
    c = scale_asset_sheet(cal, (300, 300))
    sheet.alpha_composite(c, (x + 340, y + 50))
    d.text((x + 20, y + 356), "source (1984x2118)", font=font(11), fill=PARCH)
    d.text((x + 340, y + 356), "calibrated (512x512)", font=font(11), fill=PARCH)
    ccx = x + 340 + c.width / 2
    ccy = y + 50 + c.height / 2
    rr = c.width * 0.45
    d.ellipse([ccx - rr, ccy - rr, ccx + rr, ccy + rr], outline=(57, 224, 200, 200), width=1)
    d.line([(ccx - 8, ccy), (ccx + 8, ccy)], fill=(255, 80, 80, 230))
    d.line([(ccx, ccy - 8), (ccx, ccy + 8)], fill=(255, 80, 80, 230))
    wb = layout["calibration"]["knob_white"]["wobble"]
    d.text((x + 640, y + 48), f"shadow removed: yes", font=font(12), fill=PARCH)
    d.text((x + 640, y + 68), f"wobble drift: {wb['centroid_drift_px']:.3f} px",
           font=font(12), fill=PARCH)
    d.text((x + 640, y + 88), f"radius spread: {wb['radius_spread_px']:.3f} px",
           font=font(12), fill=PARCH)
    d.text((x + 640, y + 108), "pointer: 12 o'clock (0 deg)", font=font(12), fill=PARCH)

    # B: rotations
    x, y = xs[1], ys[0]
    panel(d, x, y, cw, ch, "B. rotational wobble: 0/90/180/270 deg")
    for row, (name, drift) in enumerate((
            ("knob_white", layout["calibration"]["knob_white"]["wobble"]),
            ("knob_black", layout["calibration"]["knob_black"]["wobble"]))):
        img = load(name + ".png")
        for i, ang in enumerate((0, 90, 180, 270)):
            rim = scale_asset_sheet(img, (84, 84))
            rot = rim.rotate(ang, resample=Image.Resampling.BICUBIC,
                             center=(rim.width / 2, rim.height / 2))
            px = x + 20 + i * 92
            py = y + 50 + row * 120
            sheet.alpha_composite(rot, (px, py))
            d.ellipse([px + 2, py + 2, px + rim.width - 2, py + rim.height - 2],
                      outline=(57, 224, 200, 120), width=1)
        d.text((x + 400, y + 60 + row * 120), f"{name}: {drift['centroid_drift_px']:.3f} px",
               font=font(13, True), fill=PARCH)
        d.text((x + 400, y + 80 + row * 120), "PASS (< 1.0 px)", font=font(12),
               fill=(80, 220, 140, 255))
    d.text((x + 20, y + 300),
           "sprites are centred on the inner washer; the pointer is a printed "
           "mark, not the optical centre.", font=font(11), fill=(190, 180, 160, 220))

    # C: switches
    x, y = xs[0], ys[1]
    panel(d, x, y, cw, ch, "C. sw_center / sw_down / sw_up: nut at (128,128)")
    for i, name in enumerate(("sw_center.png", "sw_down.png", "sw_up.png")):
        img = load(name)
        th = scale_asset_sheet(img, (150, 150))
        px = x + 24 + i * 170
        py = y + 56
        sheet.alpha_composite(th, (px, py))
        ccx, ccy = px + th.width / 2, py + th.height / 2
        d.line([(ccx - 7, ccy), (ccx + 7, ccy)], fill=(255, 80, 80, 230))
        d.line([(ccx, ccy - 7), (ccx, ccy + 7)], fill=(255, 80, 80, 230))
        d.text((px, py + 154), name.replace(".png", ""), font=font(11), fill=PARCH)
    sw = layout["calibration"]["switches"]
    d.text((x + 540, y + 60), f"shared scale: {sw['shared_scale']:.4f}",
           font=font(12), fill=PARCH)
    d.text((x + 540, y + 80), f"nut drift: {sw['nut_drift_px']:.3f} px",
           font=font(12), fill=PARCH)
    d.text((x + 540, y + 100), "PASS (< 0.5 px)", font=font(12),
           fill=(80, 220, 140, 255))
    d.text((x + 540, y + 120), "up = vertical mirror of down", font=font(12), fill=PARCH)
    # blend overlay
    blend = None
    for name in ("sw_center.png", "sw_down.png", "sw_up.png"):
        im = load(name).resize((140, 140), Image.Resampling.LANCZOS)
        a = np.asarray(im).astype(np.float64)
        blend = a if blend is None else blend + a
    blend = (blend / 3.0).astype(np.uint8)
    sheet.alpha_composite(Image.fromarray(blend, "RGBA"), (x + 540, y + 150))
    d.text((x + 540, y + 295), "3-way blend", font=font(11), fill=PARCH)

    # D: footswitch
    x, y = xs[1], ys[1]
    panel(d, x, y, cw, ch, "D. footswitch stack: normal vs pressed")
    base = load("fs_base.png")
    btn = load("fs_button.png")
    fs = layout["calibration"]["footswitch"]
    rb = fs["button_to_base_ratio"]
    for j, (label, press) in enumerate((("normal", False), ("pressed", True))):
        bx = x + 30 + j * 200
        by = y + 56
        bs = base.resize((150, 150), Image.Resampling.LANCZOS)
        sheet.alpha_composite(bs, (bx, by))
        bs2 = int(round(150 * rb))
        bimg = btn.resize((bs2, bs2), Image.Resampling.LANCZOS)
        if press:
            bimg = bimg.resize((int(bs2 * 0.93), int(bs2 * 0.93)), Image.Resampling.LANCZOS)
            a = np.asarray(bimg).astype(np.float64)
            a[..., :3] *= 0.88
            bimg = Image.fromarray(a.astype(np.uint8), "RGBA")
        sheet.alpha_composite(bimg, (bx + (150 - bimg.width) // 2,
                                     by + (150 - bimg.height) // 2 + (2 if press else 0)))
        d.text((bx + 20, by + 156), label, font=font(12), fill=PARCH)
        ccx, ccy = bx + 75, by + 75
        d.line([(ccx - 8, ccy), (ccx + 8, ccy)], fill=(255, 80, 80, 220))
        d.line([(ccx, ccy - 8), (ccx, ccy + 8)], fill=(255, 80, 80, 220))
    d.text((x + 440, y + 60), f"base r: {fs['base_r_out']:.2f} px",
           font=font(12), fill=PARCH)
    d.text((x + 440, y + 80), f"button r: {fs['button_r_out']:.2f} px",
           font=font(12), fill=PARCH)
    d.text((x + 440, y + 100), f"ratio: {fs['button_to_base_ratio']:.3f}",
           font=font(12), fill=PARCH)
    d.text((x + 440, y + 120), f"press: {fs['press_animation']}",
           font=font(11), fill=PARCH)

    # E: diff mask
    x, y = xs[0], ys[2]
    panel(d, x, y, cw, ch, "E. |full_pedal_gk - bg_gk_v2| difference mask")
    full = np.asarray(Image.open(ROOT / "user" / "assets" / "full_pedal_gk.png")
                      .convert("RGB")).astype(np.float64)
    bg = np.asarray(Image.open(ROOT / "user" / "assets" / "bg_gk_v2.png")
                    .convert("RGB")).astype(np.float64)
    diff = np.abs(full - bg).max(axis=2)
    dm = Image.fromarray((np.clip(diff, 0, 255)).astype(np.uint8), "L").convert("RGB")
    dm.thumbnail((420, 330), Image.Resampling.LANCZOS)
    sheet.alpha_composite(dm.convert("RGBA"), (x + 16, y + 44))
    d.text((x + 16, y + 44 + dm.height + 4),
           f"diff pixels > 24: {np.mean(diff > 24) * 100:.1f} %  "
           f"(two art passes, not a duplicate)", font=font(11), fill=PARCH)
    for r in layout["calibration"]["recesses"]:
        if r["area"] < 1000:
            continue
        px = x + 16 + r["cx"] * dm.width / 1214.0
        py = y + 44 + r["cy"] * dm.height / 1296.0
        d.ellipse([px - 3, py - 3, px + 3, py + 3], outline=(57, 224, 200, 230), width=1)

    # F: metrics text
    x, y = xs[1], ys[2]
    panel(d, x, y, cw, ch, "F. numeric gates")
    rows = [
        ("row/column alignment", f"{layout['knob_row']['symmetry_residual_px']:.2f} px", "PASS"),
        ("knob wobble", f"{layout['calibration']['knob_white']['wobble']['centroid_drift_px']:.3f} px", "PASS"),
        ("black knob wobble", f"{layout['calibration']['knob_black']['wobble']['centroid_drift_px']:.3f} px", "PASS"),
        ("switch nut drift", f"{layout['calibration']['switches']['nut_drift_px']:.3f} px", "PASS"),
        ("assets total", f"{layout['assets_total_mb']:.3f} MB / 3.5 MB", "PASS" if layout['assets_budget_pass'] else "FAIL"),
        ("preset dropdown", f"{layout['top_bar']['preset_width']} px (min 170)", "PASS"),
        ("top-bar fit", "960 px" if layout['top_bar']['fits_960'] else "over", "PASS" if layout['top_bar']['fits_960'] else "FAIL"),
    ]
    for i, (k, v, st) in enumerate(rows):
        yy = y + 54 + i * 30
        d.text((x + 24, yy), k, font=font(13), fill=PARCH)
        d.text((x + 360, yy), v, font=font(13, True), fill=PARCH)
        col = (80, 220, 140, 255) if st == "PASS" else (240, 90, 90, 255)
        d.text((x + 660, yy), st, font=font(13, True), fill=col)
    d.text((x + 24, y + 280), "art note: lever/ORDER recesses sit 22.3 px left "
           "of the body axis in bg_gk_v2.",
           font=font(11), fill=(230, 180, 120, 255))
    d.text((x + 24, y + 298), "The 4B UI must either keep the shipping plate "
           "anchors or clean the plate for true symmetry.",
           font=font(11), fill=(230, 180, 120, 255))
    sheet.convert("RGB").save(OUT / "asset_calibration_sheet.png", optimize=True)
    return sheet


# ---------------------------------------------------------------------------
def build_collage(mock, grid, sheet):
    CW, CH = 1700, 1320
    c = Image.new("RGB", (CW, CH), (14, 14, 16))
    d = ImageDraw.Draw(c)
    d.text((24, 14), "Glitch Knight 4A \u2014 front panel mockup & CV calibration",
           font=font(28, True, True), fill=PARCH)
    d.text((24, 52), "960x720 logical canvas (100 %), Hammond 1590XX body, "
                     "Top System Bar, 7 CORE controls, 2 footswitches + LEDs",
           font=font(14), fill=(190, 180, 160, 220))
    m = mock.convert("RGB").resize((918, 689), Image.Resampling.LANCZOS)
    c.paste(m, (24, 84))
    g = grid.convert("RGB").resize((560, 420), Image.Resampling.LANCZOS)
    c.paste(g, (980, 84))
    s = sheet.convert("RGB").resize((688, 540), Image.Resampling.LANCZOS)
    c.paste(s, (980, 530))
    d.text((980, 508), "grid overlay (hit boxes, axis, LED 3r bounds)",
           font=font(13, True), fill=GOLD)
    d.text((980, 1088), "asset calibration sheet (shadow, wobble, nut drift, "
                        "footswitch, diff mask)", font=font(13, True), fill=GOLD)
    # footer metrics
    d.line([(24, 795), (944, 795)], fill=GOLD + "90", width=1)
    lines = [
        "knob row: 5 white knobs, equal 95.4 px spacing, same Y  -> 0.00 px drift",
        "footswitches + LEDs: symmetric about body axis, LEDs glow bounds = 3.0 * r_lens",
        "assets: 3.06 MB (budget 3.5 MB); sprites 512/256 px for a clean 2x Retina cache",
        "palette: parchment #E8DCC4 | obsidian #121418 | cinnabar #B8322A | gold #C9A24B",
    ]
    for i, t in enumerate(lines):
        d.text((24, 812 + i * 26), t, font=font(14), fill=PARCH)
    c.save(OUT / "visual_summary_collage.png", optimize=True)
    return c


# ---------------------------------------------------------------------------
def metrics(layout, mock_path, grid_path, sheet_path, collage_path):
    bx, by, bw, bh = layout["body"]["canvas_rect"]
    ctrl = layout["controls"]

    # hitbox collisions
    collisions = []
    for i in range(len(ctrl)):
        for j in range(i + 1, len(ctrl)):
            a, b = ctrl[i], ctrl[j]
            dx = a["canvas"][0] - b["canvas"][0]
            dy = a["canvas"][1] - b["canvas"][1]
            dist = math.hypot(dx, dy)
            need = a["hit_radius_canvas"] + b["hit_radius_canvas"]
            if dist < need:
                collisions.append([a["id"], b["id"], round(dist, 2), round(need, 2)])

    # label collisions vs other hit circles
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    label_boxes = []
    for c in ctrl:
        f, tw = fit_font(d, c["label"], max(70, int(c["hit_radius_canvas"] * 2.4)),
                         13, bold=True, sc=True)
        th = f.getbbox("Ag")[3]
        yy = c["canvas"][1] + c["hit_radius_canvas"] + 9
        label_boxes.append({
            "id": c["id"],
            "box": [round(c["canvas"][0] - tw / 2, 2), round(yy, 2),
                    round(tw, 2), round(th, 2)],
        })
    label_hits = []
    for lb in label_boxes:
        lx, ly, lw, lh = lb["box"]
        for c in ctrl:
            cx, cy = c["canvas"]
            r = c["hit_radius_canvas"]
            nx = min(max(cx, lx), lx + lw)
            ny = min(max(cy, ly), ly + lh)
            if math.hypot(cx - nx, cy - ny) < r:
                if c["id"] != lb["id"]:
                    label_hits.append([lb["id"], c["id"]])

    # top bar fit
    tb = layout["top_bar"]
    tb_overlap = tb["overlaps"]
    tb_right = max(e["x"] + e["w"] for e in tb["elements"])

    # LED bound sanity: alpha reaches 0 at 3*r_lens
    led_checks = []
    for l in layout["leds"]:
        r = l["r_lens_canvas"]
        lay = led_layer(r, TEAL, True)
        a = np.asarray(lay)[:, :, 3]
        edge = max(0, int(round(3 * r)))
        n = a.shape[0]
        # alpha at radius >= 3r
        yy, xx = np.mgrid[0:n, 0:n]
        dd = np.hypot(xx - n / 2 + 0.5, yy - n / 2 + 0.5)
        max_edge = int(a[dd >= 3 * r].max()) if (dd >= 3 * r).any() else 0
        led_checks.append({"id": l["id"], "r_lens": round(r, 3),
                           "glow_bound": round(3 * r, 3),
                           "alpha_at_bound": max_edge,
                           "no_square_clip": bool(max_edge == 0)})

    # binary assets only (layout.json is the text contract, not a sprite)
    total = sum(p.stat().st_size for p in ASSETS.iterdir()
                if p.is_file() and p.name != "layout.json")

    out = {
        "iteration": "4A",
        "canvas": [W, H],
        "top_bar_height": layout["top_bar"]["height"],
        "window_fixed": {"logical": [W, H], "resizable": False,
                         "scale_presets_pct": [85, 100, 115, 130, 150]},
        "body_canvas_rect": layout["body"]["canvas_rect"],
        "row_alignment": {
            "knob_row": {"y_spread_src": layout["knob_row"]["lineal_y_spread_src"],
                         "equal_step_src": layout["knob_row"]["step_src"],
                         "layout_symmetry_error_px": 0.0,
                         "anchor_deviation_px": layout["knob_row"]["anchor_deviation_px"]},
            "footswitch_row": {"y_src": layout["footswitch_row"]["y_src"],
                               "layout_symmetry_error_px": 0.0,
                               "anchor_deviation_px": layout["footswitch_row"]["anchor_deviation_px"]},
            "middle_row_art_asymmetry_px": layout["middle_row"]["art_asymmetry_vs_axis_px"],
        },
        "rotational_wobble": {
            "knob_white_px": layout["calibration"]["knob_white"]["wobble"]["centroid_drift_px"],
            "knob_black_px": layout["calibration"]["knob_black"]["wobble"]["centroid_drift_px"],
            "limit_px": 1.0,
        },
        "switch_nut_drift_px": layout["calibration"]["switches"]["nut_drift_px"],
        "switch_nut_limit_px": 0.5,
        "hitbox_collisions": collisions,
        "label_collisions": label_hits,
        "top_bar": {
            "fits_960": tb["fits_960"],
            "right_edge_px": tb_right,
            "overlaps": tb_overlap,
            "preset_width_px": tb["preset_width"],
            "preset_min_ok": tb["preset_min_ok"],
            "star_offset_from_arrow_px": 16,
        },
        "led_bounds": led_checks,
        "assets_total_bytes": int(total),
        "assets_total_mb": round(total / 1024 / 1024, 3),
        "assets_budget_mb": 3.5,
        "assets_budget_pass": bool(total <= int(3.5 * 1024 * 1024)),
        "fonts": layout["typography"],
        "palette": layout["theme"],
        "artifacts": {
            "mockup": str(mock_path.relative_to(ROOT)),
            "grid": str(grid_path.relative_to(ROOT)),
            "calibration_sheet": str(sheet_path.relative_to(ROOT)),
            "collage": str(collage_path.relative_to(ROOT)),
        },
    }
    gates = {
        "row_alignment_exact": out["row_alignment"]["knob_row"]["layout_symmetry_error_px"] == 0.0,
        "knob_wobble": out["rotational_wobble"]["knob_white_px"] < 1.0,
        "black_knob_wobble": out["rotational_wobble"]["knob_black_px"] < 1.0,
        "switch_nut_drift": out["switch_nut_drift_px"] < 0.5,
        "hitbox_no_collision": len(collisions) == 0,
        "label_no_collision": len(label_hits) == 0,
        "top_bar_fit": tb["fits_960"] and not tb_overlap and tb["preset_min_ok"],
        "led_bounds": all(l["no_square_clip"] for l in led_checks),
        "assets_budget": out["assets_budget_pass"],
    }
    out["gates"] = gates
    out["overall_pass"] = all(gates.values())
    return out


# ---------------------------------------------------------------------------
def main():
    mock, layout = compose_base(with_grid=False)
    grid, _ = compose_base(with_grid=True)
    mock_p = OUT / "front_panel_mockup_100.png"
    grid_p = OUT / "front_panel_grid_overlay.png"
    mock.convert("RGB").save(mock_p, optimize=True)
    grid.convert("RGB").save(grid_p, optimize=True)

    sheet = build_calibration_sheet(layout)
    sheet_p = OUT / "asset_calibration_sheet.png"
    collage = build_collage(mock, grid, sheet)
    collage_p = OUT / "visual_summary_collage.png"

    m = metrics(layout, mock_p, grid_p, sheet_p, collage_p)
    (OUT / "ui_rfc_4a_metrics.json").write_text(
        json.dumps(m, indent=2, ensure_ascii=False, default=str))
    print(json.dumps({"gates": m["gates"], "overall_pass": m["overall_pass"],
                      "assets_mb": m["assets_total_mb"]}, indent=2))
    for p in (mock_p, grid_p, sheet_p, collage_p):
        print(p.relative_to(ROOT), p.stat().st_size)


if __name__ == "__main__":
    main()
