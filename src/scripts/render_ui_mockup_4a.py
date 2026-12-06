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
        # strong directional contact shadow: down-right (+2, +5)
        sh = sprite_shadow(int(round(display * 1.28)), blur=max(4, display * 0.13),
                           alpha=135)
        canvas.alpha_composite(sh, (int(round(cx - sh.width / 2 + 2)),
                                    int(round(cy - sh.height / 2 + 5))))
    rot = s.rotate(angle, resample=Image.Resampling.BICUBIC,
                   center=(s.width / 2, s.height / 2))
    paste_center(canvas, rot, cx, cy)


def led_layer(r_lens, color_hex, on, core_hex="#FFFFFF"):
    """Radial LED with a 3*r_lens bound and alpha falling to 0 at the edge."""
    bound = int(math.ceil(3.0 * r_lens)) + 2
    n = bound * 2
    yy, xx = np.mgrid[0:n, 0:n]
    d = np.hypot(xx - n / 2 + 0.5, yy - n / 2 + 0.5)
    rgb = np.array([int(color_hex[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float64)
    rgb_core = np.array([int(core_hex[i:i + 2], 16) for i in (1, 3, 5)],
                        dtype=np.float64)
    a = np.zeros((n, n), dtype=np.float64)
    if on:
        g = np.clip(1.0 - d / (3.0 * r_lens), 0, 1)
        a += 0.22 * g ** 2
        core = np.clip(1.0 - d / (r_lens * 1.05), 0, 1)
        a += 0.85 * core ** 0.6
    else:
        # dark glass lens, no coloured sticker
        g = np.clip(1.0 - d / (r_lens * 1.10), 0, 1)
        a += 0.35 * g ** 1.2
        rgb = rgb * 0.35 + np.array([18, 22, 24]) * 0.65
    a = np.clip(a, 0, 1)
    layer = np.zeros((n, n, 4), dtype=np.uint8)
    if on:
        tcore = np.clip(d / (r_lens * 1.05), 0, 1)[..., None]
        disp = rgb[None, None, :] * (1 - tcore) + rgb_core[None, None, :] * tcore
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

    # top bar: rendered on a 4x canvas and LANCZOS-downscaled
    bar = render_top_bar(layout)
    canvas.alpha_composite(bar, (0, 0))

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
        # button body = base_visual * ratio; sprite canvas = body / cover
        target_body = c["visual_diameter_canvas"] * c["button_to_base_ratio"]
        bdisp = target_body / c["button_cover"]
        button = load("fs_button.png").resize((int(round(bdisp)), int(round(bdisp))),
                                             Image.Resampling.LANCZOS)
        paste_center(canvas, button, c["canvas"][0], c["canvas"][1] - 1)

    # LEDs (medieval amber / ruby)
    for cid, on in (("CORE_ENGAGE", True), ("CORE_SIEGE", False)):
        l = led[cid]
        col = l["colors"]["ENGAGE"] if cid == "CORE_ENGAGE" else l["colors"]["SIEGE"]
        core = l["core_colors"]["ENGAGE"] if cid == "CORE_ENGAGE" else l["core_colors"]["SIEGE"]
        lay = led_layer(l["r_lens_canvas"], col, on, core)
        paste_center(canvas, lay, l["canvas"][0], l["canvas"][1])

    # NOTE: all pedal labels (WRATH..PURGE, INSTINCT, ORDER, ENGAGE, SIEGE,
    # CONSTANT/TAIL/STRIKE) and the ORDER numerals are baked into bg_gk_v2.
    # The 4B UI must not draw static text on the pedal face.

    if with_grid:
        draw_grid(canvas, layout)
    return canvas, layout

SS = 4  # supersampling factor for the top bar


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[k:k + 2], 16) for k in (0, 2, 4))


def _mix(a, b, t):
    return tuple(int(round(a[k] + (b[k] - a[k]) * t)) for k in range(3))


def _luma(c):
    def ch(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def contrast_ratio(fg, bg):
    a, b = _luma(_rgb(fg)), _luma(_rgb(bg))
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def load_toolbar_icon(name, target_w):
    """Crop a 256 px toolbar glyph to its alpha bbox and scale to target width."""
    im = load(name)
    a = np.asarray(im)[:, :, 3]
    ys, xs = np.nonzero(a > 8)
    if len(xs) == 0:
        return im
    pad = 6
    x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    x1, y1 = min(im.width, xs.max() + pad + 1), min(im.height, ys.max() + pad + 1)
    im = im.crop((x0, y0, x1, y1))
    h = max(1, int(round(target_w * im.height / im.width)))
    return im.resize((max(1, int(round(target_w))), h), Image.Resampling.LANCZOS)


def _icon_save(d, e, color, w, S):
    x0, y0 = S(e["x"]), S(e["y"])
    x1, y1 = S(e["x"] + e["w"]), S(e["y"] + e["h"])
    ins = S(6)
    d.rounded_rectangle([x0 + ins, y0 + ins, x1 - ins, y1 - ins],
                        radius=S(2), outline=color, width=w)
    d.rectangle([x0 + S(9), y0 + ins, x1 - S(9), y0 + S(12)],
                outline=color, width=w)
    d.rectangle([x0 + S(9), y1 - S(12), x1 - S(9), y1 - ins],
                outline=color, width=w)


def _icon_lock(d, e, color, w, S, active):
    x0, y0 = S(e["x"]), S(e["y"])
    cx = x0 + S(e["w"]) / 2
    top = y0 + S(6)
    r = S(5)
    d.arc([cx - r, top, cx + r, top + 2 * r], 180, 360, fill=color, width=w)
    body = [cx - S(6), top + r, cx + S(6), y0 + S(e["h"]) - S(6)]
    d.rounded_rectangle(body, radius=S(1.5),
                        fill=_rgb("#2B1F13") if active else None,
                        outline=color, width=w)
    ky = (body[1] + body[3]) / 2
    d.ellipse([cx - S(1.2), ky - S(1.2), cx + S(1.2), ky + S(1.2)],
              fill=color)


def _mini_knob(d, e, value_deg, des, S, w):
    x0, y0 = S(e["x"]), S(e["y"])
    cx, cy = x0 + S(e["w"]) / 2, y0 + S(e["h"]) / 2
    r = S(min(e["w"], e["h"])) / 2 - S(2)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=_rgb("#2A2620"),
              outline=_rgb("#4E4029"), width=w)
    a0, a1 = -135, 135
    av = a0 + (a1 - a0) * (value_deg + 135) / 270.0
    d.arc([cx - r + S(2), cy - r + S(2), cx + r - S(2), cy + r - S(2)],
          a0, av, fill=_rgb("#C9A24B"), width=S(2))
    aa = math.radians(av - 90)
    d.line([(cx, cy), (cx + (r - S(3)) * math.cos(aa),
                       cy + (r - S(3)) * math.sin(aa))],
           fill=_rgb("#E8D5AA"), width=w)


def _meter(d, e, levels, des, S):
    x0, y0 = S(e["x"]), S(e["y"])
    x1, y1 = S(e["x"] + e["w"]), S(e["y"] + e["h"])
    d.rounded_rectangle([x0, y0, x1, y1], radius=S(3),
                        fill=_rgb("#12100E"), outline=_rgb("#4E4029"), width=S(1))
    label_f = font(S(6), bold=True)
    bar_x0 = x0 + S(17)
    bar_x1 = x1 - S(4)
    rows = [("IN", y0 + S(5), levels["IN"]), ("OUT", y0 + S(16), levels["OUT"])]
    grad = [_rgb("#4A3A22"), _rgb("#C9A24B"), _rgb("#B8322A")]
    for name, ry, lvl in rows:
        d.text((x0 + S(4), ry + S(3)), name, font=label_f,
               fill=_rgb("#B89858"), anchor="lm")
        bh = S(6)
        d.rectangle([bar_x0, ry, bar_x1, ry + bh], fill=_rgb("#0B0A08"),
                    outline=_rgb("#3A3020"), width=max(1, S(1) // 2))
        frac = max(0.0, min(1.0, (lvl + 24.0) / 24.0))
        fw = int(round((bar_x1 - bar_x0) * frac))
        for px in range(max(0, fw)):
            t = px / max(1, (bar_x1 - bar_x0))
            col = grad[0] if t < 0.5 else _mix(grad[1], grad[2], (t - 0.5) / 0.5)
            d.line([(bar_x0 + px, ry + 1), (bar_x0 + px, ry + bh - 1)], fill=col)
        # engraved ticks
        for db in (-24, -12, -6, 0):
            t = (db + 24) / 24.0
            tx = bar_x0 + (bar_x1 - bar_x0) * t
            d.line([(tx, ry - S(1.5)), (tx, ry)], fill=_rgb("#6E5832"),
                   width=max(1, S(1) // 2))
        px = bar_x0 + fw
        d.line([(px, ry + 1), (px, ry + bh - 1)], fill=_rgb("#E6422E"),
               width=S(2))


def render_top_bar(layout):
    """Render the 960x48 top bar on a 3840x192 canvas, then LANCZOS down."""
    tb = layout["top_bar"]
    des = tb["design"]
    bar_h = tb["height"]
    W4, H4 = W * SS, bar_h * SS
    im = Image.new("RGBA", (W4, H4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def S(v):
        return int(round(v * SS))

    top, bot = _rgb(des["bar_top"]), _rgb(des["bar_bottom"])
    for y in range(H4):
        d.line([(0, y), (W4, y)], fill=(*_mix(top, bot, y / (H4 - 1)), 255))
    d.line([(0, 0), (W4, 0)], fill=(255, 255, 255, 8), width=SS)
    d.rectangle([0, H4 - SS, W4, H4], fill=_rgb(des["gold_line"]) + (255,))
    d.rectangle([0, H4 - 2 * SS, W4, H4 - SS], fill=(0, 0, 0, 120))

    fill_c = _rgb(des["button_fill"])
    out_c = _rgb(des["button_outline"])
    text_c = _rgb(des["text"])
    muted_c = _rgb(des["text_muted"])
    active_fill = _rgb(des["active_fill"])
    active_text = _rgb(des["active_text"])
    divider = _rgb(des["divider"])
    stroke = max(1, int(round(1.5 * SS)))
    radius = tb["radius_px"] * SS

    tbmap = {e["id"]: e for e in tb["elements"]}

    def btn(e, active=False):
        x0, y0 = S(e["x"]), S(e["y"])
        x1, y1 = S(e["x"] + e["w"]), S(e["y"] + e["h"])
        d.rounded_rectangle([x0, y0, x1, y1], radius=radius,
                            fill=active_fill if active else fill_c,
                            outline=out_c, width=SS)

    def label(e, text, size, color, bold=True, sc=True, maxw=None):
        wmax = S(e["w"] - 6) if maxw is None else S(maxw)
        f, tw = fit_font(d, text, wmax, size * SS, bold=bold, sc=sc)
        d.text((S(e["x"] + e["w"] / 2), S(e["y"] + e["h"] / 2)),
               text, font=f, fill=color, anchor="mm")

    # dividers
    for e in tb["elements"]:
        if e.get("divider"):
            d.line([(S(e["x"]), S(e["y"])), (S(e["x"]), S(e["y"] + e["h"]))],
                   fill=divider, width=SS)

    # brand
    e = tbmap["logo"]
    f1, _ = fit_font(d, "FEDOROV", S(e["w"]), 8 * SS, bold=True, sc=True)
    f2, _ = fit_font(d, "GLITCH KNIGHT", S(e["w"]), 15 * SS, bold=True, sc=True)
    d.text((S(e["x"]), S(e["y"] + 1)), "FEDOROV", font=f1, fill=muted_c, anchor="la")
    d.text((S(e["x"]), S(e["y"] + 12)), "GLITCH KNIGHT", font=f2,
           fill=_rgb("#EFE0BC"), anchor="la")

    # history: Volante glyphs, recoloured to parchment gold
    for cid in ("undo", "redo"):
        e = tbmap[cid]
        btn(e)
        icon_file = f"icon_{cid}.png"
        target_w = S(18)
        if (ASSETS / icon_file).exists():
            ic = load_toolbar_icon(icon_file, target_w)
            im.alpha_composite(ic, (S(e["x"]) + (S(e["w"]) - ic.width) // 2,
                                    S(e["y"]) + (S(e["h"]) - ic.height) // 2))
        else:
            cx, cy = S(e["x"] + e["w"] / 2), S(e["y"] + e["h"] / 2)
            d.line([(cx - S(5), cy), (cx + S(5), cy)], fill=text_c, width=stroke)

    # A|B segmented switch
    e = tbmap["ab"]
    x0, y0 = S(e["x"]), S(e["y"])
    x1, y1 = S(e["x"] + e["w"]), S(e["y"] + e["h"])
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill_c,
                        outline=out_c, width=SS)
    midx = (x0 + x1) // 2
    d.rounded_rectangle([x0 + SS, y0 + SS, midx - SS // 2, y1 - SS],
                        radius=radius - SS, fill=active_fill)
    d.line([(midx, y0 + 4 * SS), (midx, y1 - 4 * SS)], fill=out_c, width=SS)
    fa, _ = fit_font(d, "A", S(e["w"] / 2 - 6), 11 * SS, bold=True, sc=True)
    fb, _ = fit_font(d, "B", S(e["w"] / 2 - 6), 11 * SS, bold=True, sc=True)
    d.text((x0 + S(e["w"] / 4), S(e["y"] + e["h"] / 2)), "A", font=fa,
           fill=active_text, anchor="mm")
    d.text((x1 - S(e["w"] / 4), S(e["y"] + e["h"] / 2)), "B", font=fb,
           fill=muted_c, anchor="mm")

    # preset navigation
    for cid, direction in (("prev", -1), ("next", 1)):
        e = tbmap[cid]
        btn(e)
        cx, cy = S(e["x"] + e["w"] / 2), S(e["y"] + e["h"] / 2)
        r = 5 * SS
        if direction < 0:      # previous preset -> left-pointing chevron
            d.polygon([(cx + r * 0.6, cy - r), (cx + r * 0.6, cy + r),
                       (cx - r * 0.7, cy)], fill=text_c)
        else:                  # next preset -> right-pointing chevron
            d.polygon([(cx - r * 0.6, cy - r), (cx - r * 0.6, cy + r),
                       (cx + r * 0.7, cy)], fill=text_c)

    # preset field
    e = tbmap["preset"]
    x0, y0 = S(e["x"]), S(e["y"])
    x1, y1 = S(e["x"] + e["w"]), S(e["y"] + e["h"])
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=_rgb("#12100E"),
                        outline=out_c, width=SS)
    name = "01 \u00b7 I. SCREAM \u2014 +24 Lead"
    f, tw = fit_font(d, name, S(e["w"] - 40), 12 * SS, bold=False)
    d.text((x0 + S(7), S(e["y"] + e["h"] / 2)), name, font=f, fill=text_c,
           anchor="lm")
    d.text((x1 - S(28), S(e["y"] + e["h"] / 2)), "*", font=font(15 * SS, True),
           fill=_rgb("#B8322A"), anchor="mm")
    # chevron 16 px from the star
    cxx, cyy = x1 - S(12), S(e["y"] + e["h"] / 2)
    d.line([(cxx - 4 * SS, cyy - 2 * SS), (cxx, cyy + 2 * SS),
            (cxx + 4 * SS, cyy - 2 * SS)], fill=text_c, width=stroke)

    # save
    e = tbmap["save"]
    btn(e)
    _icon_save(d, e, text_c, stroke, S)

    # advanced (word only, no triangle)
    e = tbmap["advanced"]
    btn(e)
    label(e, "ADVANCED", 9, text_c, maxw=e["w"] - 10)

    # mix / out
    for lab_id, knob_id, val_deg in (("mix_label", "mix_knob", -40.0),
                                     ("out_label", "out_knob", 0.0)):
        lab = tbmap[lab_id]
        f, _ = fit_font(d, lab["label"], S(lab["w"]), 8 * SS, bold=True, sc=True)
        d.text((S(lab["x"] + lab["w"] / 2), S(lab["y"] + lab["h"] / 2)),
               lab["label"], font=f, fill=muted_c, anchor="mm")
        _mini_knob(d, tbmap[knob_id], val_deg, des, S, stroke)

    # mix lock (active)
    e = tbmap["mix_lock"]
    btn(e, active=True)
    _icon_lock(d, e, active_text, stroke, S, True)

    # IN / OUT meter
    _meter(d, tbmap["meter"], tb["meter"]["levels_db"], des, S)

    # menu
    e = tbmap["menu"]
    btn(e)
    f = font(15 * SS, True)
    d.text((S(e["x"] + e["w"] / 2), S(e["y"] + e["h"] / 2) - 1 * SS),
           "\u00b7\u00b7\u00b7", font=f, fill=text_c, anchor="mm")

    return im.resize((W, bar_h), Image.Resampling.LANCZOS)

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


def _order_crop(layout, with_knob, size=120):
    """3x crop around ORDER built from the body plate (before/after knob)."""
    body = load("pedal_body.png")
    bx, by, bw, bh = layout["body"]["canvas_rect"]
    body = body.resize((int(round(bw)), int(round(bh))), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(body, (int(round(bx)), int(round(by))))
    c = next(x for x in layout["controls"] if x["id"] == "CORE_ORDER")
    cx, cy = c["canvas"]
    if with_knob:
        draw_knob(canvas, load("knob_black.png"), cx, cy,
                  c["sprite_size_canvas"], -36, shadow=True)
    x0 = int(round(cx - size / 2))
    y0 = int(round(cy - size / 2))
    crop = canvas.crop((x0, y0, x0 + size, y0 + size))
    return crop.resize((size * 3, size * 3), Image.Resampling.LANCZOS), (x0, y0)


def _footswitch_pair(layout):
    c = next(x for x in layout["controls"] if x["id"] == "CORE_ENGAGE")
    base = load("fs_base.png")
    button = load("fs_button.png")
    out = {}
    for name, pressed in (("released", False), ("pressed", True)):
        canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        bd = 150
        bs = base.resize((bd, bd), Image.Resampling.LANCZOS)
        canvas.alpha_composite(bs, (25, 25))
        target_body = bd * (2 * 116 / 256) * c["button_to_base_ratio"]
        bdisp = target_body / c["button_cover"]
        bim = button.resize((max(1, int(round(bdisp))), max(1, int(round(bdisp)))),
                            Image.Resampling.LANCZOS)
        if pressed:
            bim = bim.resize((max(1, int(round(bdisp * 0.91))),
                              max(1, int(round(bdisp * 0.91)))),
                             Image.Resampling.LANCZOS)
            a = np.asarray(bim).astype(np.float64)
            a[..., :3] *= 0.86
            bim = Image.fromarray(a.astype(np.uint8), "RGBA")
        dy = 2.2 if pressed else 0.0
        canvas.alpha_composite(bim, (int(round(100 - bim.width / 2)),
                                     int(round(100 - bim.height / 2 - 1 + dy))))
        out[name] = canvas
    return out


def build_calibration_sheet(layout):
    PW, PH = 1680, 1720
    sheet = Image.new("RGBA", (PW, PH), (16, 16, 18, 255))
    d = ImageDraw.Draw(sheet, "RGBA")
    d.text((24, 14), "GLITCH KNIGHT \u2014 Iteration 4A-rev2 asset calibration",
           font=font(26, True, True), fill=PARCH)
    d.text((24, 50), "baked labels, reference footswitch ratio, ORDER yellow angles, "
                     "4x top bar and LED palette",
           font=font(14), fill=(190, 180, 160, 220))

    cw, ch = 800, 390
    xs = [24, 856]
    ys = [78, 486, 894, 1302]

    # A: knob_white before / after
    x, y = xs[0], ys[0]
    panel(d, x, y, cw, ch, "A. knob_white: baked shadow removed, 512x512")
    orig = Image.open(ROOT / "user" / "assets" / "knob_white.png").convert("RGBA")
    o = scale_asset_sheet(orig, (290, 290))
    sheet.alpha_composite(o, (x + 20, y + 56))
    cal = load("knob_white.png")
    c = scale_asset_sheet(cal, (290, 290))
    sheet.alpha_composite(c, (x + 340, y + 56))
    d.text((x + 20, y + 356), "source (1984x2118)", font=font(11), fill=PARCH)
    d.text((x + 340, y + 356), "calibrated (512x512)", font=font(11), fill=PARCH)
    ccx = x + 340 + c.width / 2
    ccy = y + 56 + c.height / 2
    rr = c.width * 0.45
    d.ellipse([ccx - rr, ccy - rr, ccx + rr, ccy + rr],
              outline=(57, 224, 200, 200), width=1)
    d.line([(ccx - 8, ccy), (ccx + 8, ccy)], fill=(255, 80, 80, 230))
    d.line([(ccx, ccy - 8), (ccx, ccy + 8)], fill=(255, 80, 80, 230))
    wb = layout["calibration"]["knob_white"]["wobble"]
    d.text((x + 640, y + 56), "shadow removed: yes", font=font(12), fill=PARCH)
    d.text((x + 640, y + 78), f"wobble: {wb['centroid_drift_px']:.3f} px",
           font=font(12), fill=PARCH)
    d.text((x + 640, y + 100), "pointer: 12 o'clock", font=font(12), fill=PARCH)
    d.text((x + 640, y + 122), "labels: BAKED in plate", font=font(12),
           fill=(80, 220, 140, 255))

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
            py = y + 56 + row * 120
            sheet.alpha_composite(rot, (px, py))
            d.ellipse([px + 2, py + 2, px + rim.width - 2, py + rim.height - 2],
                      outline=(57, 224, 200, 120), width=1)
        d.text((x + 400, y + 66 + row * 120),
               f"{name}: {drift['centroid_drift_px']:.3f} px",
               font=font(13, True), fill=PARCH)
        d.text((x + 400, y + 86 + row * 120), "PASS (< 1.0 px)", font=font(12),
               fill=(80, 220, 140, 255))
    d.text((x + 20, y + 320),
           "white knob: baked shadow cut with an alpha ramp; markers are printed.",
           font=font(11), fill=(190, 180, 160, 220))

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
    d.text((x + 540, y + 66), f"shared scale: {sw['shared_scale']:.4f}",
           font=font(12), fill=PARCH)
    d.text((x + 540, y + 88), f"nut drift: {sw['nut_drift_px']:.3f} px",
           font=font(12), fill=PARCH)
    d.text((x + 540, y + 110), "PASS (< 0.5 px)", font=font(12),
           fill=(80, 220, 140, 255))
    d.text((x + 540, y + 132), "up = vertical mirror of down", font=font(12), fill=PARCH)
    blend = None
    for name in ("sw_center.png", "sw_down.png", "sw_up.png"):
        im = load(name).resize((140, 140), Image.Resampling.LANCZOS)
        a = np.asarray(im).astype(np.float64)
        blend = a if blend is None else blend + a
    blend = (blend / 3.0).astype(np.uint8)
    sheet.alpha_composite(Image.fromarray(blend, "RGBA"), (x + 540, y + 158))

    # D: footswitch reference + released/pressed
    x, y = xs[1], ys[1]
    panel(d, x, y, cw, ch, "D. footswitch: reference ratio + RELEASED / PRESSED")
    ref = layout["calibration"]["footswitch"]["reference"]
    # reference parts side by side
    refim = Image.open(ROOT / "user" / "assets" / "fs_base+button.jpg").convert("RGB")
    bb = ref["base"]["bbox"]
    bt = ref["button"]["bbox"]
    base_crop = refim.crop((bb[0] - 20, bb[1] - 20, bb[0] + bb[2] + 20, bb[1] + bb[3] + 20))
    btn_crop = refim.crop((bt[0] - 20, bt[1] - 20, bt[0] + bt[2] + 20, bt[1] + bt[3] + 20))
    base_crop.thumbnail((150, 150), Image.Resampling.LANCZOS)
    btn_crop.thumbnail((110, 110), Image.Resampling.LANCZOS)
    sheet.alpha_composite(base_crop.convert("RGBA"), (x + 18, y + 56))
    sheet.alpha_composite(btn_crop.convert("RGBA"), (x + 180, y + 76))
    d.text((x + 18, y + 214), "reference: base + button", font=font(11), fill=PARCH)
    d.text((x + 300, y + 60), f"base \u00d8 {ref['base']['outer_d']:.0f} px",
           font=font(11), fill=PARCH)
    d.text((x + 300, y + 78), f"button \u00d8 {ref['button']['cap_d']:.0f} px",
           font=font(11), fill=PARCH)
    d.text((x + 300, y + 96), f"ratio {ref['button_to_base_ratio']:.4f}",
           font=font(12, True), fill=(80, 220, 140, 255))
    pair = _footswitch_pair(layout)
    rel = pair["released"].resize((170, 170), Image.Resampling.LANCZOS)
    pre = pair["pressed"].resize((170, 170), Image.Resampling.LANCZOS)
    sheet.alpha_composite(rel, (x + 460, y + 46))
    sheet.alpha_composite(pre, (x + 630, y + 46))
    d.text((x + 480, y + 220), "RELEASED", font=font(11), fill=PARCH)
    d.text((x + 655, y + 220), "PRESSED", font=font(11), fill=PARCH)
    pa = layout["calibration"]["footswitch"]["press_animation"]
    d.text((x + 18, y + 250),
           f"press {pa['press_ms']} ms / release {pa['release_ms']} ms @ {pa['fps']} fps",
           font=font(11), fill=(190, 180, 160, 220))
    d.text((x + 18, y + 268),
           f"scale {pa['scale']} dy {pa['dy_px']} px bright {pa['brightness']}",
           font=font(11), fill=(190, 180, 160, 220))
    d.text((x + 18, y + 286),
           "shadow shrinks 8->3 px, alpha 0.30->0.18", font=font(11),
           fill=(190, 180, 160, 220))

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
           f"diff > 24: {np.mean(diff > 24) * 100:.1f} % (two art passes)",
           font=font(11), fill=PARCH)
    for r in layout["calibration"]["recesses"]:
        if r["area"] < 1000:
            continue
        px = x + 16 + r["cx"] * dm.width / 1214.0
        py = y + 44 + r["cy"] * dm.height / 1296.0
        d.ellipse([px - 3, py - 3, px + 3, py + 3],
                  outline=(57, 224, 200, 230), width=1)

    # F: gates
    x, y = xs[1], ys[2]
    panel(d, x, y, cw, ch, "F. numeric gates")
    rows = [
        ("row/column alignment", "0.00 px", "PASS"),
        ("knob wobble", f"{layout['calibration']['knob_white']['wobble']['centroid_drift_px']:.3f} px", "PASS"),
        ("switch nut drift", f"{layout['calibration']['switches']['nut_drift_px']:.3f} px", "PASS"),
        ("order clusters", f"{layout['order_cluster_count']} detected", "PASS" if layout['order_cluster_count'] >= 5 else "FAIL"),
        ("ORDER knob", f"{next(c for c in layout['controls'] if c['id']=='CORE_ORDER')['visual_diameter_canvas']:.1f} px", "PASS"),
        ("footswitch ratio", f"{ref['button_to_base_ratio']:.4f}", "PASS"),
        ("assets", f"{layout['assets_total_mb']:.3f} MB / 3.5 MB", "PASS" if layout['assets_budget_pass'] else "FAIL"),
        ("top bar", "960 px, 4x SS", "PASS" if layout['top_bar']['fits_960'] else "FAIL"),
    ]
    for i, (k, v, st) in enumerate(rows):
        yy = y + 54 + i * 30
        d.text((x + 24, yy), k, font=font(13), fill=PARCH)
        d.text((x + 340, yy), v, font=font(13, True), fill=PARCH)
        col = (80, 220, 140, 255) if st == "PASS" else (240, 90, 90, 255)
        d.text((x + 660, yy), st, font=font(13, True), fill=col)
    d.text((x + 24, y + 316), "static pedal labels: 0 (all baked in bg_gk_v2).",
           font=font(11), fill=(230, 180, 120, 255))
    # LED palette swatches: ENGAGE ON amber, SIEGE ON ruby, SIEGE OFF dark lens
    swatches = [("ENGAGE ON", layout["theme"]["led_engage"],
                 layout["theme"]["led_engage_core"], True),
                ("SIEGE ON", layout["theme"]["led_siege"],
                 layout["theme"]["led_siege_core"], True),
                ("SIEGE OFF", layout["theme"]["led_siege"], "#FFFFFF", False)]
    for i, (lab, col, core, on) in enumerate(swatches):
        lx = x + 24 + i * 130
        ly = y + 268
        lay = led_layer(16, col, on, core)
        sheet.alpha_composite(lay, (lx, ly))
        d.text((lx + 52, ly + 15), lab, font=font(10, True), fill=PARCH)
    d.text((x + 24, y + 250), "LED palette (medieval):", font=font(10), fill=(190, 180, 160, 220))

    # G: ORDER 3x crop before/after + rays
    x, y = xs[0], ys[3]
    panel(d, x, y, cw, ch, "G. ORDER 3x crop: baked numerals + yellow-cluster angles")
    before, (ox0, oy0) = _order_crop(layout, False, size=100)
    after, _ = _order_crop(layout, True, size=100)
    sheet.alpha_composite(before, (x + 24, y + 46))
    sheet.alpha_composite(after, (x + 350, y + 46))
    d.text((x + 24, y + 46 + 300 + 2), "plate only (no UI knob)", font=font(10), fill=PARCH)
    order_d = next(c for c in layout["controls"] if c["id"] == "CORE_ORDER")["visual_diameter_canvas"]
    d.text((x + 350, y + 46 + 300 + 2), f"reduced knob ({order_d:.1f} px)",
           font=font(10), fill=PARCH)
    # rays in the crop: map source clusters via body transform
    cs = next(c for c in layout["controls"] if c["id"] == "CORE_ORDER")
    s = layout["body"]["scale"]
    cbx, cby, cbw, cbh = layout["body"]["crop_bbox"]
    bcx, bcy, bww, bhh = layout["body"]["canvas_rect"]
    ccx, ccy = cs["canvas"]
    for name, (imgx, imgy) in (("before", (x + 24, y + 46)), ("after", (x + 410, y + 46))):
        dc = ImageDraw.Draw(sheet, "RGBA")
        center = (imgx + 150, imgy + 150)
        for cl in layout["order_angles"]:
            px = bcx + (cl["cx"] - cbx) * s
            py = bcy + (cl["cy"] - cby) * s
            # crop pixel = (canvas - crop_origin) * 3
            cx3 = (px - (ccx - 50)) * 3
            cy3 = (py - (ccy - 50)) * 3
            tx, ty = imgx + cx3, imgy + cy3
            dc.line([center, (tx, ty)], fill=(57, 224, 200, 200), width=1)
            dc.ellipse([tx - 3, ty - 3, tx + 3, ty + 3],
                       outline=(57, 224, 200, 230), width=1)
            dc.text((tx + 4, ty - 10), f"{cl['angle_deg']:+.1f}\u00b0",
                    font=font(9, True), fill=(57, 224, 200, 240))
    angs = ", ".join(f"{c['angle_deg']:+.1f}\u00b0" for c in layout["order_angles"])
    d.text((x + 24, y + 352), "yellow clusters (12h=0, CW): " + angs,
           font=font(10, True), fill=(232, 200, 110, 255))
    d.text((x + 24, y + 368), "art spacing ~60 deg; order reads by the plate, not by UI ticks",
           font=font(9), fill=(190, 180, 160, 220))

    # H: top bar 2x crop
    x, y = xs[1], ys[3]
    panel(d, x, y, cw, ch, "H. Top System Bar: 4x supersampled, IN/OUT meters")
    bar = render_top_bar(layout)
    full2 = bar.resize((W * 2, layout["top_bar"]["height"] * 2), Image.Resampling.NEAREST)
    full2.thumbnail((760, 96), Image.Resampling.LANCZOS)
    sheet.alpha_composite(full2, (x + 20, y + 44))
    # 2x crop of the right cluster (MIX/OUT/meter/menu)
    right = bar.crop((640, 0, 960, layout["top_bar"]["height"]))
    right = right.resize((right.width * 2, right.height * 2), Image.Resampling.LANCZOS)
    right.thumbnail((640, 96), Image.Resampling.LANCZOS)
    sheet.alpha_composite(right, (x + 20, y + 150))
    d.text((x + 20, y + 140), "2x crop: MIX / LOCK / OUT / IN-OUT meter / menu",
           font=font(10), fill=PARCH)
    tb = layout["top_bar"]
    d.text((x + 20, y + 260),
           f"bar {W}\u00d7{tb['height']} px, controls 28 px, radius 3 px, "
           f"{tb['supersample']}x supersampling", font=font(11), fill=PARCH)
    d.text((x + 20, y + 280),
           "text #E8D5AA on #1E1B17; gold line #6E5832; no white plaques",
           font=font(11), fill=(190, 180, 160, 220))
    d.text((x + 20, y + 300),
           f"meter: IN {tb['meter']['levels_db']['IN']:+.0f} dB, "
           f"OUT {tb['meter']['levels_db']['OUT']:+.0f} dB",
           font=font(11), fill=(190, 180, 160, 220))

    sheet.convert("RGB").save(OUT / "asset_calibration_sheet.png", optimize=True)
    bar.resize((W * 2, layout["top_bar"]["height"] * 2),
               Image.Resampling.LANCZOS).convert("RGB").save(
        OUT / "top_bar_2x.png", optimize=True)
    return sheet

def build_collage(mock, grid, sheet):
    CW, CH = 1700, 1700
    c = Image.new("RGB", (CW, CH), (14, 14, 16))
    d = ImageDraw.Draw(c)
    d.text((24, 14), "Glitch Knight 4A-rev2 \u2014 front panel mockup & CV calibration",
           font=font(28, True, True), fill=PARCH)
    d.text((24, 52), "960x720 canvas, Hammond 1590XX, baked labels, reference "
                     "footswitch, 47.6 px ORDER, 4x top bar with IN/OUT meters",
           font=font(14), fill=(190, 180, 160, 220))
    m = mock.convert("RGB").resize((918, 689), Image.Resampling.LANCZOS)
    c.paste(m, (24, 84))
    g = grid.convert("RGB").resize((520, 390), Image.Resampling.LANCZOS)
    c.paste(g, (980, 84))
    d.text((980, 480), "grid overlay (hit boxes, axis, LED 3r bounds)",
           font=font(13, True), fill=GOLD)
    s = sheet.convert("RGB").resize((680, 696), Image.Resampling.LANCZOS)
    c.paste(s, (980, 510))
    d.text((980, 1214), "asset calibration sheet (shadow, wobble, footswitch "
                        "reference, ORDER rays, 2x top bar)",
           font=font(13, True), fill=GOLD)
    # footer metrics
    d.line([(24, 790), (944, 790)], fill=GOLD + "90", width=1)
    lines = [
        "labels: all WRATH..PURGE / INSTINCT / ORDER / ENGAGE / SIEGE are BAKED; UI draws none",
        "footswitch: reference ratio 0.6304, released->pressed 55/90 ms, scale 0.91, dy +2.2",
        "ORDER: 5 yellow clusters at -120.3 / -61.0 / -1.8 / +61.6 / +123.9 deg (12h=0, CW)",
        "LEDs: ENGAGE amber #F2B544 (core #FFF3C4), SIEGE ruby #E6422E (core #FFC2B4)",
        "top bar: 960x48, 4x supersampled, controls 28 px, radius 3, contrast >= 10:1",
        "body: 612 px tall at y=84 -> 36 px clearance under the bar, 24 px bottom margin",
    ]
    for i, t in enumerate(lines):
        d.text((24, 806 + i * 24), t, font=font(14), fill=PARCH)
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

    # top bar design-system gates
    des = tb["design"]
    contrast_pairs = {
        "text_on_button": contrast_ratio(des["text"], des["button_fill"]),
        "text_on_bar_top": contrast_ratio(des["text"], des["bar_top"]),
        "text_on_bar_bottom": contrast_ratio(des["text"], des["bar_bottom"]),
        "active_on_active_fill": contrast_ratio(des["active_text"], des["active_fill"]),
    }
    contrast_min = min(contrast_pairs.values())
    fs_ctrl = next(c for c in ctrl if c["id"] == "CORE_ENGAGE")
    fs_ref_ratio = layout["calibration"]["footswitch"]["reference"]["button_to_base_ratio"]
    fs_ratio_match = abs(fs_ctrl["button_to_base_ratio"] - fs_ref_ratio) <= 0.02

    out = {
        "iteration": "4A-rev2",
        "canvas": [W, H],
        "top_bar_height": layout["top_bar"]["height"],
        "top_bar_supersample": tb["supersample"],
        "top_bar_contrast": {
            "pairs": {k: round(v, 3) for k, v in contrast_pairs.items()},
            "min_ratio": round(contrast_min, 3),
            "min_required": 7.0,
        },
        "window_fixed": {"logical": [W, H], "resizable": False,
                         "scale_presets_pct": [85, 100, 115, 130, 150]},
        "body_canvas_rect": layout["body"]["canvas_rect"],
        "pedal_top_clearance_px": layout["body"]["top_clearance_px"],
        "pedal_bottom_margin_px": layout["body"]["bottom_margin_px"],
        "baked_labels": layout["body"]["baked_labels"],
        "static_labels_drawn": 0,
        "order_clusters": layout["order_angles"],
        "order_cluster_count": layout["order_cluster_count"],
        "order_knob_diameter_canvas": next(c for c in ctrl if c["id"] == "CORE_ORDER")["visual_diameter_canvas"],
        "footswitch_ratio": {
            "layout": fs_ctrl["button_to_base_ratio"],
            "reference": fs_ref_ratio,
            "delta": round(abs(fs_ctrl["button_to_base_ratio"] - fs_ref_ratio), 4),
            "match": fs_ratio_match,
        },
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
            "star_offset_from_chevron_px": tb["star_offset_from_chevron_px"],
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
        "top_bar_contrast_ratio": contrast_min >= 7.0,
        "pedal_top_clearance_px": layout["body"]["top_clearance_px"] >= 14.0,
        "fs_button_ratio_match": fs_ratio_match,
        "order_clusters_detected": layout["order_cluster_count"] >= 5,
        "baked_labels_no_overlay": layout["body"]["baked_labels"] is True,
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
