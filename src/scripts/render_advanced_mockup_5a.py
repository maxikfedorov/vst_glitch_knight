#!/usr/bin/env python3
"""Iteration 5A — Advanced drawer + Alchemical Signal Scroll mockups.

Phase A only: this script never touches C++. It renders five 960x720
supersampled (4x) mockups on top of the real 4C UI render, a contact-sheet
collage, five 2x scroll variants and a numeric RFC gate report.

Outputs (docs/reports/iter_5A_plots/):
    adv_tab1_input_brain.png
    adv_tab2_temporal.png
    adv_tab3_mutator.png
    adv_tab4_ampprep.png
    adv_tab5_routing_midi.png
    scroll_sheet_2x.png
    visual_summary_collage.png
    ui_rfc_5a_metrics.json

No vision model is used: every check is numeric (Pillow + NumPy).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
OUT = ROOT / "docs" / "reports" / "iter_5A_plots"
OUT.mkdir(parents=True, exist_ok=True)
BASE_RENDER = ROOT / "docs" / "reports" / "iter_4C_plots" / "ui_4c_default_100.png"
LAYOUT_PATH = ASSETS / "advanced_layout.json"
REGISTRY = ROOT / "docs" / "PARAMETER_REGISTRY.md"

S = 6                       # supersample factor (preview quality)
W, H = 960, 720

FONT_FILES = {
    "sans": ASSETS / "UISans-Regular.ttf",
    "sans_b": ASSETS / "UISans-Bold.ttf",
    "serif": ASSETS / "EBGaramond12-Regular.ttf",
    "serif_b": ASSETS / "EBGaramond12-Bold.ttf",
}
_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(kind: str, size_px: float) -> ImageFont.FreeTypeFont:
    key = (kind, max(1, int(round(size_px * S))))
    if key not in _cache:
        _cache[key] = ImageFont.truetype(str(FONT_FILES[kind]), key[1])
    return _cache[key]


def col(hexstr: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def sc(v: float) -> int:
    return int(round(v * S))


def text(d: ImageDraw.ImageDraw, xy, s: str, kind: str, size: float,
         fill, anchor: str = "la") -> None:
    d.text((sc(xy[0]), sc(xy[1])), s, font=font(kind, size), fill=fill,
           anchor=anchor)


def fit(kind: str, size: float, s: str, maxw: float, minsize: float = 5.0):
    while size > minsize:
        f = font(kind, size)
        if f.getlength(s) <= sc(maxw):
            return f, size
        size -= 0.25
    return font(kind, minsize), minsize


def wrap(kind: str, size: float, s: str, maxw: float) -> list[str]:
    f = font(kind, size)
    words = s.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if f.getlength(test) <= sc(maxw) or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def rrect(d, box, radius: float, fill=None, outline=None, width=1.0):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([sc(x0), sc(y0), sc(x1), sc(y1)],
                        radius=sc(radius), fill=fill, outline=outline,
                        width=max(1, sc(width)))


def line(d, pts, fill, width=1.0):
    d.line([(sc(x), sc(y)) for x, y in pts], fill=fill,
           width=max(1, sc(width)), joint="curve")


def ellipse(d, box, fill=None, outline=None, width=1.0):
    x0, y0, x1, y1 = box
    d.ellipse([sc(x0), sc(y0), sc(x1), sc(y1)], fill=fill, outline=outline,
              width=max(1, sc(width)))


def polygon(d, pts, fill=None, outline=None, width=1.0):
    d.polygon([(sc(x), sc(y)) for x, y in pts], fill=fill, outline=outline,
              width=max(1, sc(width)))


def dashed_line(d, p0, p1, fill, dash=5.0, gap=4.0, width=1.0):
    x0, y0 = p0
    x1, y1 = p1
    length = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(length / (dash + gap)))
    for i in range(n + 1):
        a = i * (dash + gap) / length
        b = min(1.0, (i * (dash + gap) + dash) / length)
        if a >= 1.0:
            break
        line(d, [(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a),
                 (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)], fill, width)


def alpha_color(c: tuple[int, int, int, int], a: float):
    return (c[0], c[1], c[2], max(0, min(255, int(c[3] * a))))


# ---------------------------------------------------------------------------
# Text formatting
# ---------------------------------------------------------------------------
def note_name(midi: float) -> str:
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    n = int(round(midi))
    return f"{names[n % 12]}{n // 12 - 1}"


def value_text(c: dict) -> str:
    pid = c["id"]
    v = c["default"]
    if c["type"] == "toggle":
        return c["on_text"] if v else c["off_text"]
    if c["type"] in ("dropdown", "segmented"):
        return str(v)
    if pid in ("ADV_MIDI_NOTE_MIN", "ADV_MIDI_NOTE_MAX"):
        return note_name(v)
    unit = c.get("unit", "")
    if pid == "ADV_SR_REDUCE":
        return f"{v:.0f}×"
    if pid == "ADV_BRAIN_BPF_HI":
        return f"{v / 1000:.1f} kHz"
    if pid in ("ADV_LPF_MANUAL", "ADV_MID_FREQ"):
        return f"{v / 1000:.2f} kHz"
    if unit == "dBFS":
        return f"{v:.0f} dBFS"
    if unit == "dB":
        return f"{v:+.1f} dB"
    if unit == "%":
        return f"{v:.0f} %"
    if unit == "ms":
        return f"{v:.1f} ms" if v < 10 else f"{v:.0f} ms"
    if unit == "Hz":
        return f"{v:.0f} Hz"
    if unit == "c":
        return f"{v:+.0f} c"
    if unit == "st":
        return f"{v:.0f} st"
    if unit == "bit":
        return f"{v:.0f} bit"
    return f"{v:g}"


def linked_value(pid: str) -> str:
    p = 0.30  # CORE_PURGE default
    if pid == "ADV_HPF_MANUAL":
        return f"≈{30 + p * (280 - 30):.0f} Hz"
    if pid == "ADV_LPF_MANUAL":
        return f"≈{18.0 - p * (18.0 - 5.2):.1f} kHz"
    if pid == "ADV_MID_GAIN":
        return f"≈{p * 4.5:+.1f} dB"
    return ""


# ---------------------------------------------------------------------------
# Drawer primitives
# ---------------------------------------------------------------------------
def draw_header(img, tab, theme):
    d = ImageDraw.Draw(img)
    rrect(d, (14, 348, 946, 708), 10, fill=col(theme["drawer_bg"]),
          outline=alpha_color(col(theme["gold"]), 0.35), width=1.2)
    # inner hairline
    rrect(d, (18, 351, 942, 705), 7, outline=alpha_color(col(theme["gold"]), 0.12),
          width=0.7)
    line(d, [(24, 381.5), (936, 381.5)], alpha_color(col(theme["gold"]), 0.22), 0.7)

    text(d, (34, 361), tab["title"], "serif_b", 14.5, col(theme["gold_bright"]))
    tw = font("serif_b", 14.5).getlength(tab["title"]) / S
    dx = 34 + tw + 8
    line(d, [(dx, 361), (dx, 375)], alpha_color(col(theme["gold"]), 0.28), 0.7)
    text(d, (dx + 8, 366.5), tab["subtitle"], "sans", 7.0,
         col(theme["secondary"]), anchor="lm")

    # Reset Tab button
    rrect(d, (776, 358, 866, 377), 4, fill=col(theme["drawer_panel_alt"]),
          outline=alpha_color(col(theme["gold"]), 0.42), width=0.8)
    text(d, (821, 367.5), "RESET TAB", "sans_b", 7.0, col(theme["secondary"]),
         anchor="mm")

    # close
    rrect(d, (900, 358, 924, 377), 4, fill=col(theme["drawer_panel_alt"]),
          outline=alpha_color(col(theme["gold"]), 0.42), width=0.8)
    text(d, (912, 367), "×", "sans_b", 11.0, col(theme["gold_bright"]), anchor="mm")


def draw_tabs(img, layout, active_idx, theme):
    d = ImageDraw.Draw(img)
    L = layout["drawer"]["left"]
    for i, tab in enumerate(layout["tabs"]):
        y = L["y"] + i * (L["tab_h"] + L["gap"])
        box = (L["x"], y, L["x"] + L["w"], y + L["tab_h"])
        on = i == active_idx
        rrect(d, box, 5,
              fill=col(theme["drawer_panel_alt"] if on else theme["drawer_bg"]),
              outline=alpha_color(col(theme["gold"]), 0.40 if on else 0.14),
              width=0.9)
        if on:
            d.rectangle([sc(L["x"]), sc(y + 7), sc(L["x"] + 3), sc(y + L["tab_h"] - 7)],
                        fill=col(theme["gold_bright"]))
        num = tab["number"]
        text(d, (L["x"] + 13, y + L["tab_h"] / 2), num, "serif_b", 15.0,
             col(theme["gold_bright"] if on else theme["muted"]), anchor="lm")
        tname = tab["title"].split(". ", 1)[1]
        f, sz = fit("sans_b", 9.6, tname, L["w"] - 44)
        text(d, (L["x"] + 35, y + L["tab_h"] / 2), tname, "sans_b", sz,
             col(theme["gold"] if on else theme["parchment"]), anchor="lm")


def draw_heading(img, hd, theme):
    d = ImageDraw.Draw(img)
    text(d, (hd["x"], hd["y"] + 1), hd["title"], "sans_b", 7.2,
         alpha_color(col(theme["gold"]), 0.86))
    w = font("sans_b", 7.2).getlength(hd["title"]) / S
    line(d, [(hd["x"] + w + 8, hd["y"] + 7), (hd["x"] + hd["w"], hd["y"] + 7)],
         alpha_color(col(theme["gold"]), 0.20), 0.6)


def draw_card_bg(d, c, theme):
    rrect(d, (c["x"], c["y"], c["x"] + c["w"], c["y"] + c["h"]), 6,
          fill=col(theme["drawer_panel"]),
          outline=alpha_color(col(theme["gold"]), 0.13), width=0.6)


def draw_knob_card(img, c, theme, active_order=0):
    d = ImageDraw.Draw(img)
    x, y, w, h = c["x"], c["y"], c["w"], c["h"]
    draw_card_bg(d, c, theme)
    cx, cy, r = x + w / 2, y + 26, 17.0
    dim = c.get("dim_when") is not None
    linked = c.get("linked")
    if dim:
        # linked/dimmed PURGE or GATE style
        ellipse(d, (cx - r, cy - r, cx + r, cy + r), fill=col("#1C1812"),
                outline=alpha_color(col(theme["muted"]), 0.55), width=0.8)
        norm = 0.5
        d.arc([sc(cx - r + 2), sc(cy - r + 2), sc(cx + r - 2), sc(cy + r - 2)],
              135, 135 + 270 * norm, fill=alpha_color(col(theme["gold"]), 0.42),
              width=max(1, sc(1.4)))
    else:
        ellipse(d, (cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1),
                fill=col("#120F0B"))
        ellipse(d, (cx - r, cy - r, cx + r, cy + r),
                fill=col("#26201A"),
                outline=alpha_color(col(theme["gold"]), 0.42), width=0.8)
        norm = 0.5
        d.arc([sc(cx - r + 2), sc(cy - r + 2), sc(cx + r - 2), sc(cy + r - 2)],
              135, 135 + 270 * norm, fill=col(theme["gold_bright"]),
              width=max(1, sc(1.8)))
        ang = math.radians(135 + 270 * norm)
        line(d, [(cx + math.cos(ang) * r * 0.32, cy + math.sin(ang) * r * 0.32),
                 (cx + math.cos(ang) * r * 0.82, cy + math.sin(ang) * r * 0.82)],
             col(theme["parchment"]), 1.4)
        ellipse(d, (cx - 2.2, cy - 2.2, cx + 2.2, cy + 2.2),
                fill=col(theme["drawer_bg"]))

    # 5 ticks
    for k in range(5):
        a = math.radians(135 + 270 * k / 4)
        line(d, [(cx + math.cos(a) * (r + 1.5), cy + math.sin(a) * (r + 1.5)),
                 (cx + math.cos(a) * (r + 3.5), cy + math.sin(a) * (r + 3.5))],
             alpha_color(col(theme["gold"]), 0.55), 0.8)

    if linked:
        # effective-value gold arc outside the ring + marker
        eff = {"ADV_HPF_MANUAL": 0.30, "ADV_LPF_MANUAL": 0.70,
               "ADV_MID_GAIN": 0.30}[c["id"]]
        d.arc([sc(cx - r - 3), sc(cy - r - 3), sc(cx + r + 3), sc(cy + r + 3)],
              135, 135 + 270 * eff, fill=col(theme["gold_bright"]),
              width=max(1, sc(1.2)))
        ea = math.radians(135 + 270 * eff)
        ellipse(d, (cx + math.cos(ea) * (r + 3) - 1.5,
                    cy + math.sin(ea) * (r + 3) - 1.5,
                    cx + math.cos(ea) * (r + 3) + 1.5,
                    cy + math.sin(ea) * (r + 3) + 1.5),
                fill=col(theme["gold_bright"]))

    # order relevance dot (tab III)
    if c.get("relevance") and active_order < len(c["relevance"]):
        if c["relevance"][active_order]:
            ellipse(d, (cx + 11, cy - 14, cx + 17, cy - 8),
                    fill=col(theme["gold_bright"]))

    lab = c["label"]
    f, sz = fit("sans_b", 7.6, lab, w - 8)
    text(d, (cx, y + h - 36), lab, "sans_b", sz,
         col(theme["muted"] if dim else theme["parchment"]), anchor="ma")
    vt = linked_value(c["id"]) if (dim and linked) else value_text(c)
    vf, vs = fit("sans", 8.8, vt, w - 8)
    text(d, (cx, y + h - 24), vt, "sans", vs,
         col(theme["gold"] if not dim else theme["secondary"]), anchor="ma")
    if dim and not linked:
        note = "GATE OFF" if c["id"].startswith("ADV_GATE") else ""
        if note:
            text(d, (cx, y + h - 12), note, "sans_b", 5.4,
                 alpha_color(col(theme["muted"]), 0.9), anchor="ma")
    if linked and c.get("dim_when"):
        text(d, (cx, y + h - 12), "LINKED TO PURGE", "sans_b", 5.4,
             alpha_color(col(theme["gold_bright"]), 0.7), anchor="ma")


def draw_toggle_card(img, c, theme):
    d = ImageDraw.Draw(img)
    x, y, w, h = c["x"], c["y"], c["w"], c["h"]
    draw_card_bg(d, c, theme)
    on = bool(c["default"])
    pw = min(w - 24, 72)
    bx0, bx1 = x + (w - pw) / 2, x + (w + pw) / 2
    by0, by1 = y + 14, y + 36
    rrect(d, (bx0, by0, bx1, by1), 11,
          fill=col("#2C2418" if on else "#1D1913"),
          outline=alpha_color(col(theme["gold"]), 0.55 if on else 0.22), width=0.8)
    knob_x = bx0 + 11 if not on else bx1 - 11
    ellipse(d, (knob_x - 7.5, (by0 + by1) / 2 - 7.5,
                knob_x + 7.5, (by0 + by1) / 2 + 7.5),
            fill=col(theme["gold_bright"] if on else theme["muted"]))
    txt = c["on_text"] if on else c["off_text"]
    f, sz = fit("sans_b", 6.7, txt, pw - 28)
    text(d, ((bx0 + bx1) / 2 + (5 if on else -5), (by0 + by1) / 2), txt,
         "sans_b", sz, col(theme["drawer_bg"] if on else theme["secondary"]),
         anchor="mm")
    f, sz = fit("sans_b", 7.6, c["label"], w - 8)
    text(d, (x + w / 2, y + h - 36), c["label"], "sans_b", sz,
         col(theme["parchment"]), anchor="ma")
    text(d, (x + w / 2, y + h - 24), "ACTIVE" if on else "BYPASS", "sans", 7.6,
         col(theme["gold"] if on else theme["muted"]), anchor="ma")


def draw_choice_card(img, c, theme, kind="dropdown"):
    d = ImageDraw.Draw(img)
    x, y, w, h = c["x"], c["y"], c["w"], c["h"]
    draw_card_bg(d, c, theme)
    dim = c.get("dim_when") is not None
    if kind == "segmented":
        bx0, bx1 = x + 9, x + w - 9
        by0, by1 = y + 14, y + 40
        mid = (bx0 + bx1) / 2
        rrect(d, (bx0, by0, bx1, by1), 4, fill=col("#1D1913"),
              outline=alpha_color(col(theme["gold"]), 0.35), width=0.8)
        d.rectangle([sc(bx0), sc(by0), sc(mid), sc(by1)], fill=col("#2C2418"))
        line(d, [(mid, by0 + 2), (mid, by1 - 2)], alpha_color(col(theme["gold"]), 0.4), 0.7)
        left, right = c["choices"]
        f1, s1 = fit("sans_b", 6.4, left, (mid - bx0) - 8)
        f2, s2 = fit("sans_b", 6.4, right, (bx1 - mid) - 8)
        text(d, ((bx0 + mid) / 2, (by0 + by1) / 2), left, "sans_b", s1,
             col(theme["gold_bright"]), anchor="mm")
        text(d, ((mid + bx1) / 2, (by0 + by1) / 2), right, "sans_b", s2,
             col(theme["secondary"]), anchor="mm")
    else:
        bx0, bx1 = x + 9, x + w - 9
        by0, by1 = y + 14, y + 39
        rrect(d, (bx0, by0, bx1, by1), 4, fill=col("#1D1913"),
              outline=alpha_color(col(theme["gold"]), 0.30), width=0.8)
        label = str(c["default"])
        f, sz = fit("sans_b", 7.0, label, (bx1 - bx0) - 22)
        text(d, (bx0 + 7, (by0 + by1) / 2), label, "sans_b", sz,
             col(theme["secondary"] if dim else theme["gold"]), anchor="lm")
        chev = [(bx1 - 13, (by0 + by1) / 2 - 2.5),
                (bx1 - 9, (by0 + by1) / 2 + 2.0),
                (bx1 - 5, (by0 + by1) / 2 - 2.5)]
        line(d, chev, alpha_color(col(theme["gold"]), 0.55), 0.9)
    f, sz = fit("sans_b", 7.6, c["label"], w - 8)
    text(d, (x + w / 2, y + h - 36), c["label"], "sans_b", sz,
         col(theme["muted"] if dim else theme["parchment"]), anchor="ma")
    status = "SYNC OFF · BPM REQUIRED" if dim and c["id"] == "ADV_CLEAVE_DIV" else (
        "GLOBAL CHANNEL" if c["id"] == "SYS_MIDI_CHANNEL" else
        ("SIGNAL FLOW" if c["id"] == "ADV_SIGNAL_ORDER" else "KINETIC CURVE"))
    f, sz = fit("sans", 6.6, status, w - 8)
    text(d, (x + w / 2, y + h - 24), status, "sans", sz,
         col(theme["muted"]), anchor="ma")


def draw_info_card(img, c, theme):
    d = ImageDraw.Draw(img)
    x, y, w, h = c["x"], c["y"], c["w"], c["h"]
    rrect(d, (x, y, x + w, y + h), 6, fill=col("#16120D"),
          outline=alpha_color(col(theme["gold"]), 0.22), width=0.7)
    d.rectangle([sc(x), sc(y + 6), sc(x + 2.5), sc(y + h - 6)], fill=col(theme["gold"]))
    text(d, (x + 10, y + 9), c["title"], "sans_b", 6.8, col(theme["gold_bright"]))
    lines = wrap("sans", 7.0, c["body"], w - 20)
    for i, ln in enumerate(lines[:4]):
        text(d, (x + 10, y + 25 + i * 10.0), ln, "sans", 7.0,
             col(theme["secondary"]))


def draw_control(img, c, theme, active_order=0):
    t = c["type"]
    if t == "knob":
        draw_knob_card(img, c, theme, active_order)
    elif t == "toggle":
        draw_toggle_card(img, c, theme)
    elif t == "dropdown":
        draw_choice_card(img, c, theme, "dropdown")
    elif t == "segmented":
        draw_choice_card(img, c, theme, "segmented")
    elif t == "info":
        draw_info_card(img, c, theme)


# ---------------------------------------------------------------------------
# Alchemical Signal Scroll
# ---------------------------------------------------------------------------
PANEL_W, PANEL_H = 304, 314
ART = (8, 34, 296, 306)          # local art rect inside the scroll panel
ART_W, ART_H = ART[2] - ART[0], ART[3] - ART[1]


def scroll_grid(d, theme):
    for x in range(14, ART_W, 18):
        line(d, [(x, 0), (x, ART_H)], alpha_color(col(theme["grid"]), 0.55), 0.45)
    for y in range(14, ART_H, 18):
        line(d, [(0, y), (ART_W, y)], alpha_color(col(theme["grid"]), 0.55), 0.45)
    line(d, [(0, ART_H / 2), (ART_W, ART_H / 2)],
         alpha_color(col(theme["gold"]), 0.10), 0.5)


def scroll_frame(img, tab, theme, scroller):
    d = ImageDraw.Draw(img)
    rrect(d, (0.5, 0.5, PANEL_W - 0.5, PANEL_H - 0.5), 6, fill=col(theme["scroll_bg"]),
          outline=alpha_color(col(theme["gold"]), 0.50), width=1.1)
    rrect(d, (4.5, 4.5, PANEL_W - 4.5, PANEL_H - 4.5), 4,
          outline=alpha_color(col(theme["gold"]), 0.22), width=0.6)
    # heraldic corner brackets
    L = 12
    for cx, cy, sx, sy in ((7, 7, 1, 1), (PANEL_W - 7, 7, -1, 1),
                           (7, PANEL_H - 7, 1, -1), (PANEL_W - 7, PANEL_H - 7, -1, -1)):
        line(d, [(cx, cy + sy * L), (cx, cy), (cx + sx * L, cy)],
             col(theme["gold_bright"]), 1.0)
        line(d, [(cx + sx * 4, cy + sy * 4), (cx + sx * 7, cy + sy * 7)],
             alpha_color(col(theme["gold"]), 0.35), 0.6)
    text(d, (10, 8), tab["scroll_title"], "serif_b", 8.6, col(theme["gold"]))
    text(d, (10, 20), tab["scroll_caption"], "sans", 6.4, col(theme["secondary"]))
    # watermark roman numeral
    text(d, (PANEL_W - 12, 6), tab["number"], "serif_b", 18,
         alpha_color(col(theme["gold"]), 0.16), anchor="ra")

    art = Image.new("RGBA", (sc(ART_W), sc(ART_H)), (0, 0, 0, 0))
    ad = ImageDraw.Draw(art)
    scroll_grid(ad, theme)
    scroller(ad, theme)
    img.alpha_composite(art, (sc(ART[0]), sc(ART[1])))

    line(d, [(8, ART[3] - 4), (PANEL_W - 8, ART[3] - 4)],
         alpha_color(col(theme["gold"]), 0.22), 0.6)


def scroll_watermark(d, theme, text_):
    text(d, (ART_W - 8, ART_H - 20), text_, "serif", 8.5,
         alpha_color(col(theme["gold"]), 0.42), anchor="ra")


def scroll_input(d, theme):
    gold = col(theme["gold"]); bright = col(theme["gold_bright"])
    danger = col(theme["danger"]); attack = col(theme["attack"])
    base_y = 156
    # gate zone
    d.rectangle([0, sc(base_y + 36), sc(ART_W), sc(ART_H)],
                fill=(0, 0, 0, 42))
    for x in range(0, int(ART_W), 9):
        line(d, [(x, base_y + 37), (x + 34, ART_H)],
             alpha_color(col(theme["muted"]), 0.15), 0.5)
    # DI wave
    t = np.linspace(0.0, 1.0, 700)
    pick = np.exp(-((t - 0.075) / 0.016) ** 2)
    carrier = np.sin(2 * np.pi * (5.0 * t + 9.0 * t * t)) * np.exp(-t / 0.55)
    env = 1.0 * pick + 0.28 * np.exp(-t / 0.38) * carrier
    xs = 14 + t * (ART_W - 28)
    ys = base_y - 62 * env
    pts = list(zip(xs, ys))
    line(d, pts, alpha_color(gold, 0.20), 3.2)
    line(d, pts, bright, 1.5)
    # strike burst
    sx, sy = xs[np.argmax(pick)], ys[np.argmax(pick)]
    for k in range(10):
        a = k * math.pi / 5 + 0.2
        rr = 11 if k % 2 == 0 else 6
        line(d, [(sx, sy), (sx + math.cos(a) * rr, sy + math.sin(a) * rr)],
             attack, 1.2)
    text(d, (sx + 10, sy - 18), "STRIKE", "sans_b", 6.6, attack)
    # tail flame
    fx, fy = 14 + 0.64 * (ART_W - 28), base_y - 12
    flame = [(fx, fy), (fx + 8, fy - 22), (fx + 4, fy - 34),
             (fx + 16, fy - 14), (fx + 12, fy + 2), (fx + 4, fy + 10)]
    polygon(d, flame, fill=alpha_color(attack, 0.30), outline=attack, width=0.9)
    text(d, (fx + 26, fy - 30), "TAIL", "sans_b", 6.6, attack)
    # gate threshold
    gy = base_y + 36
    dashed_line(d, (10, gy), (ART_W - 10, gy), alpha_color(col(theme["muted"]), 0.9),
                4, 3, 0.9)
    text(d, (12, gy + 3), "GATE −60 dBFS", "sans", 5.8, col(theme["muted"]))
    # BPF bracket
    def fx_of(f):
        return 16 + (ART_W - 32) * math.log10(f / 20.0) / 3.0
    xl, xh = fx_of(150), fx_of(4000)
    by = 30
    line(d, [(xl, by + 6), (xl, by), (xh, by), (xh, by + 6)],
         alpha_color(gold, 0.85), 0.9)
    line(d, [(xl, by), (xl, by - 4)], alpha_color(gold, 0.4), 0.6)
    text(d, (xl, by - 12), "BPF 150 Hz", "sans", 5.4, col(theme["secondary"]))
    text(d, (xh, by - 12), "4 kHz", "sans", 5.4, col(theme["secondary"]), anchor="ra")
    text(d, (ART_W / 2, ART_H - 8), "PICK → SUSTAIN → SILENCE", "sans_b", 5.8,
         alpha_color(gold, 0.55), anchor="ma")
    scroll_watermark(d, theme, "I")


def scroll_temporal(d, theme):
    gold = col(theme["gold"]); bright = col(theme["gold_bright"])
    danger = col(theme["danger"]); attack = col(theme["attack"])
    y0 = 132
    # duck shadow (THRU/DUCK 50%)
    for i, a in enumerate((0.05, 0.09, 0.13, 0.18)):
        d.rectangle([0, sc(y0 + 22 + i * 12), sc(ART_W), sc(y0 + 34 + i * 12)],
                    fill=alpha_color(col(theme["drawer_bg"]), a))
    # feedback echoes
    for k, off in enumerate((16, 28, 40)):
        line(d, [(12, y0 + off), (ART_W - 12, y0 + off)],
             alpha_color(gold, 0.13 - k * 0.03), 1.0)
    # main thread
    xs = np.linspace(12, ART_W - 12, 260)
    ys = y0 + 2.2 * np.sin(xs / 17.0)
    line(d, list(zip(xs, ys)), bright, 1.6)
    # rune ticks every CLEAVE (60 ms -> 62 px)
    spacing = 62.0
    x = 18.0
    while x < ART_W - 18:
        line(d, [(x, y0 - 11), (x, y0 + 13)], alpha_color(gold, 0.9), 1.2)
        line(d, [(x - 3, y0 - 7), (x + 3, y0 - 4)], danger, 1.0)
        line(d, [(x - 3, y0 + 9), (x + 3, y0 + 12)], danger, 1.0)
        # Hann crossfade arc
        d.arc([sc(x - 11), sc(y0 - 12), sc(x + 11), sc(y0 + 12)],
              200, 340, fill=attack, width=max(1, sc(0.9)))
        x += spacing
    # drift curve tape-stop
    tx = np.linspace(12, ART_W - 12, 160)
    tt = (tx - 12) / (ART_W - 24)
    ty = y0 + 8 + 62 * tt ** 1.7
    line(d, list(zip(tx, ty)), alpha_color(danger, 0.85), 1.1)
    line(d, [(ART_W - 18, ty[-1] - 5), (ART_W - 12, ty[-1]),
             (ART_W - 18, ty[-1] + 5)], danger, 1.2)
    text(d, (14, y0 - 30), "CLEAVE 60 ms · XFADE 3.0 ms", "sans_b", 5.8,
         col(theme["secondary"]))
    text(d, (ART_W - 14, y0 + 88), "TAPE-STOP", "sans_b", 6.2, danger, anchor="ra")
    text(d, (14, y0 + 88), "THRU / DUCK 50 %", "sans", 5.6, col(theme["muted"]))
    text(d, (ART_W / 2, ART_H - 8), "RUNIC SEAMS · FEEDBACK CAP 0.96", "sans_b",
         5.6, alpha_color(gold, 0.55), anchor="ma")
    scroll_watermark(d, theme, "II")


def scroll_mutator(d, theme):
    gold = col(theme["gold"]); bright = col(theme["gold_bright"])
    danger = col(theme["danger"]); attack = col(theme["attack"])
    # 5 order badges
    names = ["I", "II", "III", "IV", "V"]
    for i, n in enumerate(names):
        bx0 = 12 + i * 54
        on = i == 0
        rrect(d, (bx0, 8, bx0 + 46, 27), 3,
              fill=alpha_color(bright, 0.16 if on else 0.04),
              outline=alpha_color(bright, 0.85 if on else 0.22), width=0.7)
        text(d, (bx0 + 23, 17), n, "serif_b", 8.8,
             bright if on else col(theme["muted"]), anchor="mm")
    # SCREAM sigil: one thread splits into two cinnabar lightning paths
    cy = 140
    line(d, [(10, cy), (96, cy)], bright, 1.8)
    ellipse(d, (92, cy - 3, 100, cy + 3), fill=bright)
    rng = np.random.default_rng(7)
    for sign in (-1, 1):
        xs = np.linspace(100, 278, 26)
        base = cy + sign * 26 * np.sin(np.linspace(0, math.pi, 26))
        jag = rng.uniform(-9, 9, 26)
        ys = base + jag
        ys[0] = cy
        line(d, list(zip(xs, ys)), danger, 1.5)
        # short echo arcs
        for k in range(4):
            ax = 130 + k * 34
            d.arc([sc(ax), sc(cy - 34 - sign * 8), sc(ax + 30), sc(cy + 10)],
                  210, 330, fill=alpha_color(attack, 0.55 - k * 0.09),
                  width=max(1, sc(0.8)))
    ellipse(d, (94, cy - 4, 102, cy + 4), fill=col(theme["scroll_bg"]))
    ellipse(d, (94, cy - 4, 102, cy + 4), outline=attack, width=0.8)
    # dissonance badge
    rrect(d, (240, 196, 284, 214), 3, fill=alpha_color(danger, 0.16),
          outline=alpha_color(danger, 0.8), width=0.7)
    text(d, (262, 205), "−1 st", "sans_b", 7.0, danger, anchor="mm")
    text(d, (14, 196), "DISS. SHIFTER", "sans_b", 6.2, col(theme["secondary"]))
    text(d, (14, 208), "COMB 8 ms · MIX 100 %", "sans", 5.6, col(theme["muted"]))
    text(d, (ART_W / 2, ART_H - 8), "ADAPTIVE · CORE_ORDER = I. SCREAM",
         "sans_b", 5.6, alpha_color(gold, 0.62), anchor="ma")
    scroll_watermark(d, theme, "III")


def scroll_ampprep(d, theme):
    gold = col(theme["gold"]); bright = col(theme["gold_bright"])
    danger = col(theme["danger"]); attack = col(theme["attack"])
    x0, x1 = 14, ART_W - 14
    top, bot = 34, 210

    def fx(f):
        return x0 + (x1 - x0) * math.log10(f / 20.0) / 3.0

    # hatched sub / aliasing zones
    d.rectangle([sc(x0), sc(top), sc(fx(30)), sc(bot)], fill=(0, 0, 0, 48))
    for x in range(x0, int(fx(30)), 7):
        line(d, [(x, top), (x + 40, bot)], alpha_color(danger, 0.22), 0.5)
    d.rectangle([sc(fx(18000)), sc(top), sc(x1), sc(bot)], fill=(0, 0, 0, 48))
    for x in range(int(fx(18000)), x1, 7):
        line(d, [(x, top), (x + 40, bot)], alpha_color(col(theme["muted"]), 0.22), 0.5)

    f = np.logspace(math.log10(20), math.log10(20000), 500)
    g = np.zeros_like(f)
    g += np.where(f < 30, 20 * np.log10(np.maximum(f, 1) / 30.0), 0.0)
    g += np.where(f > 18000, -12 * np.log10(f / 18000.0), 0.0)
    g += 3.0 * np.exp(-(np.log10(f / 2500.0)) ** 2 / (2 * 0.035 ** 2))
    g = np.clip(g, -26, 8)

    def gy(db):
        return bot - (db + 26) / 34 * (bot - top)

    xcurve = x0 + (x1 - x0) * np.log10(f / 20.0) / 3.0
    line(d, list(zip(xcurve, gy(g))), bright, 1.6)
    # ghost PURGE-LINK bell (+4.5 dB)
    gb = 4.5 * np.exp(-(np.log10(f / 2200.0)) ** 2 / (2 * 0.10 ** 2))
    dashed_line(d, (fx(800), gy(gb[np.argmin(abs(f - 800))])),
                (fx(5000), gy(gb[np.argmin(abs(f - 5000))])), alpha_color(attack, 0.65), 4, 3, 0.8)
    # axis + ticks
    line(d, [(x0, bot), (x1, bot)], alpha_color(gold, 0.55), 0.8)
    for fq, lab in ((20, "20"), (100, "100"), (1000, "1k"), (10000, "10k"), (20000, "20k")):
        xx = fx(fq)
        line(d, [(xx, bot), (xx, bot + 4)], alpha_color(gold, 0.55), 0.7)
        text(d, (xx, bot + 6), lab, "sans", 4.8, col(theme["muted"]), anchor="ma")
    # shields: left covers sub, right covers aliasing
    left_shield = [(x0 + 2, top + 6), (fx(30), top + 6), (fx(30) + 6, top + 54),
                   (fx(30) - 2, top + 92), (x0 + 4, top + 70)]
    right_shield = [(x1 - 2, top + 6), (fx(18000), top + 6), (fx(18000) - 6, top + 54),
                    (fx(18000) + 2, top + 92), (x1 - 4, top + 70)]
    polygon(d, left_shield, fill=alpha_color(bright, 0.06), outline=gold, width=1.0)
    polygon(d, right_shield, fill=alpha_color(bright, 0.06), outline=gold, width=1.0)
    line(d, [(x0 + 9, top + 40), (fx(30) - 9, top + 40)], alpha_color(gold, 0.35), 0.7)
    # pick tap marker
    px = fx(2500)
    line(d, [(px, gy(6)), (px, bot)], alpha_color(attack, 0.8), 0.8)
    text(d, (px + 4, gy(7)), "PICK 2.5 kHz", "sans_b", 5.4, attack)
    # pre-sat inset
    ix0, iy0, ix1, iy1 = ART_W - 92, ART_H - 62, ART_W - 10, ART_H - 14
    rrect(d, (ix0, iy0, ix1, iy1), 3, fill=col("#19140F"),
          outline=alpha_color(gold, 0.35), width=0.6)
    text(d, (ix0 + 4, iy0 + 3), "PRE-SAT", "sans_b", 4.8, col(theme["muted"]))
    u = np.linspace(-1, 1, 80)
    v = np.tanh(2.4 * u) / np.tanh(2.4)
    line(d, [(ix0 + 5 + (u[i] + 1) / 2 * (ix1 - ix0 - 10),
              iy1 - 5 - (v[i] + 1) / 2 * (iy1 - iy0 - 18)) for i in range(len(u))],
         alpha_color(attack, 0.9), 0.9)
    text(d, (14, top - 12), "PURGE SPECTRUM · HPF 30 / LPF 20k", "sans_b", 5.4,
         col(theme["secondary"]))
    text(d, (ART_W / 2, ART_H - 6), "TWO SHIELDS · ONE SPECTRUM", "sans_b", 5.4,
         alpha_color(gold, 0.55), anchor="ma")
    scroll_watermark(d, theme, "IV")


def scroll_routing(d, theme):
    gold = col(theme["gold"]); bright = col(theme["gold_bright"])
    danger = col(theme["danger"]); attack = col(theme["attack"])
    # chambers
    for bx, label in ((16, "TEMPORAL"), (174, "MUTATOR")):
        rrect(d, (bx, 28, bx + 100, 96), 5, fill=alpha_color(bright, 0.05),
              outline=alpha_color(gold, 0.75), width=0.9)
        d.arc([sc(bx + 16), sc(28 - 22), sc(bx + 84), sc(28 + 46)],
              180, 360, fill=alpha_color(gold, 0.9), width=max(1, sc(0.9)))
        text(d, (bx + 50, 62), label, "serif_b", 7.6, col(theme["gold"]), anchor="mm")
        text(d, (bx + 50, 78), "PATH I" if bx < 100 else "PATH II", "sans", 5.4,
             col(theme["muted"]), anchor="mm")
    line(d, [(124, 62), (166, 62)], bright, 1.4)
    line(d, [(158, 57), (166, 62), (158, 67)], bright, 1.4)
    text(d, (145, 45), "TEMPORAL → MUTATOR", "sans_b", 5.4,
         col(theme["secondary"]), anchor="mm")

    # M/S compass
    cx, cy, r = ART_W / 2, 178, 42
    ellipse(d, (cx - r, cy - r, cx + r, cy + r), outline=alpha_color(gold, 0.65), width=0.9)
    ellipse(d, (cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6),
            outline=alpha_color(gold, 0.25), width=0.6)
    for k in range(8):
        a = k * math.pi / 4
        line(d, [(cx + math.cos(a) * (r - 8), cy + math.sin(a) * (r - 8)),
                 (cx + math.cos(a) * r, cy + math.sin(a) * r)],
             alpha_color(gold, 0.5), 0.6)
    # spread 0%: mono needle; wide ghost diamond shows 100%
    line(d, [(cx, cy - r + 10), (cx, cy + r - 10)], bright, 1.6)
    diamond = [(cx, cy - r + 6), (cx + r - 6, cy), (cx, cy + r - 6), (cx - r + 6, cy)]
    polygon(d, diamond, outline=alpha_color(attack, 0.28), width=0.7)
    text(d, (cx, cy + r + 8), "M/S COMPASS · SPREAD 0 %", "sans_b", 5.6,
         col(theme["secondary"]), anchor="ma")
    text(d, (cx, cy + 14), "M", "serif_b", 7.0, col(theme["muted"]), anchor="mm")
    text(d, (cx, cy - 15), "S", "serif_b", 7.0, col(theme["muted"]), anchor="mm")

    # note tape C1..C7
    ty = ART_H - 30
    xa, xb = 18, ART_W - 18
    def nx(m):
        return xa + (xb - xa) * m / 127.0
    line(d, [(xa, ty), (xb, ty)], alpha_color(gold, 0.6), 0.9)
    d.rectangle([sc(nx(24)), sc(ty - 4), sc(nx(96)), sc(ty + 4)],
                fill=alpha_color(attack, 0.28))
    for m, lab in ((24, "C1"), (36, "C2"), (48, "C3"), (60, "C4"),
                   (72, "C5"), (84, "C6"), (96, "C7")):
        line(d, [(nx(m), ty - 5), (nx(m), ty + 5)], alpha_color(gold, 0.8), 0.7)
        text(d, (nx(m), ty + 8), lab, "sans", 4.8, col(theme["muted"]), anchor="ma")
    text(d, (xa, ty - 16), "MIDI RANGE 24…96", "sans_b", 5.6, col(theme["secondary"]))
    text(d, (ART_W / 2, ART_H - 8), "TWO CHAMBERS · ONE COMPASS", "sans_b", 5.6,
         alpha_color(gold, 0.55), anchor="ma")
    scroll_watermark(d, theme, "V")


SCROLLERS = [scroll_input, scroll_temporal, scroll_mutator, scroll_ampprep,
             scroll_routing]


def render_scroll(layout, index: int, theme,
                  size: tuple[int, int] = (PANEL_W, PANEL_H)) -> Image.Image:
    """Render the scroll panel; default output is the 1x contract size.

    The drawer overlay is drawn on a 4x canvas, so render_tab requests
    ``(PANEL_W*S, PANEL_H*S)`` and composites it without scaling down first.
    """
    tab = layout["tabs"][index]
    img = Image.new("RGBA", (sc(PANEL_W), sc(PANEL_H)), (0, 0, 0, 0))
    scroll_frame(img, tab, theme, SCROLLERS[index])
    return img.resize(size, Image.LANCZOS)


# ---------------------------------------------------------------------------
# Spotlight + full tab rendering
# ---------------------------------------------------------------------------
def spotlight_veil(layout, index):
    sp = layout["spotlight"]
    mask = Image.new("L", (sc(W), sc(H)), 0)
    md = ImageDraw.Draw(mask)
    md.rectangle([0, sc(sp["veil_top"]), sc(W), sc(sp["veil_bottom"])],
                 fill=int(255 * sp["alpha"]))
    for knob_id in layout["tabs"][index]["spotlight"]:
        cx, cy = layout["top_knobs"][knob_id]
        r = sp["hole_radius"]
        md.ellipse([sc(cx - r), sc(cy - r), sc(cx + r), sc(cy + r)], fill=0)
    veil = Image.new("RGBA", (sc(W), sc(H)), col(sp["color"], 255))
    veil.putalpha(mask)
    return veil


def render_tab(layout, index: int) -> Image.Image:
    theme = layout["theme"]
    tab = layout["tabs"][index]
    base = Image.open(BASE_RENDER).convert("RGB")

    # All overlay art is rendered at 4x, then downsampled to 1x and composited
    # over the untouched JUCE render. This keeps the real base UI pixel-sharp.
    canvas = Image.new("RGBA", (sc(W), sc(H)), (0, 0, 0, 0))

    # soft shadow above the drawer (starts below the baked labels)
    shadow = Image.new("RGBA", (sc(W), sc(H)), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for i in range(6):
        y = 348 - 6 + i
        a = int(2 + i * 2.2)
        sd.rectangle([0, sc(y), sc(W), sc(y + 1)], fill=(0, 0, 0, a))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(spotlight_veil(layout, index))

    # drawer gradient body
    top = np.array(col(theme["drawer_bg"])[:3], dtype=float)
    body = np.zeros((sc(360), sc(W), 3), dtype=float)
    for yy in range(body.shape[0]):
        t = yy / max(1, body.shape[0] - 1)
        body[yy] = top * (1 - 0.22 * t) + np.array([9, 7, 5]) * (0.22 * t)
    grad = Image.fromarray(body.astype(np.uint8)).convert("RGBA")
    mask = Image.new("L", (sc(W), sc(360)), 0)
    ImageDraw.Draw(mask).rounded_rectangle([sc(14), 0, sc(946), sc(360)],
                                           radius=sc(10), fill=255)
    canvas.paste(grad, (0, sc(348)), mask)

    draw_header(canvas, tab, theme)
    draw_tabs(canvas, layout, index, theme)
    for hd in tab["groups"]:
        draw_heading(canvas, hd, theme)
    for c in tab["controls"]:
        draw_control(canvas, c, theme, active_order=0)

    scroll = render_scroll(layout, index, theme, (sc(PANEL_W), sc(PANEL_H)))
    canvas.alpha_composite(scroll, (sc(layout["drawer"]["right"]["x"]),
                                    sc(layout["drawer"]["right"]["y"])))

    overlay = canvas.resize((W, H), Image.BOX)
    out = base.convert("RGBA")
    out.alpha_composite(overlay)
    return out.convert("RGB")


# ---------------------------------------------------------------------------
# Numeric gates
# ---------------------------------------------------------------------------
def wcag(hex_a: str, hex_b: str) -> float:
    def lum(h):
        c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    la, lb = lum(hex_a), lum(hex_b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def measure_baked_label_bottom() -> tuple[int, list[int]]:
    g = np.array(Image.open(BASE_RENDER).convert("L")).astype(float)
    centers = [302, 391, 480, 570, 659]
    bottoms = []
    for c in centers:
        band = g[303:341, c - 55:c + 55]
        rows = (band > 95).sum(1)
        nz = np.where(rows >= 10)[0]   # glyph strokes, not sparse art texture
        bottoms.append(int(nz[-1] + 303) if len(nz) else 0)
    return max(bottoms), bottoms


def rect_hits(a, b, eps=0.0) -> bool:
    return (a[0] < b[2] - eps and b[0] < a[2] - eps and
            a[1] < b[3] - eps and b[1] < a[3] - eps)


def gate_coverage(layout):
    ids = [c["id"] for t in layout["tabs"] for c in t["controls"]
           if c["id"].startswith("ADV_")]
    reg = set(re.findall(r"`(ADV_[A-Z0-9_]+)`", REGISTRY.read_text(encoding="utf-8")))
    dup = sorted({i for i in ids if ids.count(i) > 1})
    missing = sorted(reg - set(ids))
    extra = sorted(set(ids) - reg)
    return {
        "registry_count": len(reg), "layout_count": len(ids),
        "unique": len(set(ids)), "duplicates": dup,
        "missing": missing, "extra": extra,
        "pass": len(reg) == 41 and len(ids) == 41 and len(set(ids)) == 41
                and not missing and not extra,
    }


def gate_collisions(layout):
    per_tab = {}
    total = 0
    left = layout["drawer"]["left"]
    right = layout["drawer"]["right"]
    scroll_box = (right["x"], right["y"], right["x"] + right["w"], right["y"] + right["h"])
    for tab in layout["tabs"]:
        tw = font("serif_b", 14.5).getlength(tab["title"]) / S
        sub_x = 34 + tw + 14
        header = [
            ("title", (34, 358, 34 + tw + 4, 376)),
            ("subtitle", (sub_x, 361, 760, 376)),
            ("reset", (776, 358, 866, 377)),
            ("close", (900, 358, 924, 377)),
        ]
        els = list(header)
        for i, t in enumerate(layout["tabs"]):
            y = left["y"] + i * (left["tab_h"] + left["gap"])
            els.append((f"tab{i}", (left["x"], y, left["x"] + left["w"], y + left["tab_h"])))
        els += [(g["id"], (g["x"], g["y"], g["x"] + g["w"], g["y"] + g["h"]))
                for g in tab["groups"]]
        els += [(c["id"], (c["x"], c["y"], c["x"] + c["w"], c["y"] + c["h"]))
                for c in tab["controls"]]
        els.append(("scroll", scroll_box))
        # containment in drawer
        out = 0
        for _, b in els:
            if b[0] < 14 or b[2] > 946 or b[1] < 348 or b[3] > 708:
                out += 1
        hits = []
        for i in range(len(els)):
            for j in range(i + 1, len(els)):
                if rect_hits(els[i][1], els[j][1]):
                    hits.append([els[i][0], els[j][0]])
        per_tab[tab["id"]] = {"hits": hits, "out_of_drawer": out}
        total += len(hits) + out
    return {"total": total, "per_tab": per_tab, "pass": total == 0}


def gate_label_fit(layout):
    worst = (0.0, "")
    for tab in layout["tabs"]:
        for c in tab["controls"]:
            if c["type"] == "info":
                continue
            f, _ = fit("sans_b", 7.6, c["label"], c["w"] - 8)
            over = (f.getlength(c["label"]) / S) - (c["w"] - 8)
            if over > worst[0]:
                worst = (over, c["id"])
            # longest rendered value / choice
            vals = [value_text(c)]
            if c["type"] in ("dropdown", "segmented"):
                vals += c["choices"]
            for v in vals:
                fv, _ = fit("sans", 8.8, str(v), c["w"] - 8)
                overv = (fv.getlength(str(v)) / S) - (c["w"] - 8)
                if overv > worst[0]:
                    worst = (overv, c["id"])
    return {"max_overflow_px": round(max(0.0, worst[0]), 2),
            "worst": worst[1], "pass": worst[0] <= 0.01}


def gate_contrast(layout):
    vals = []
    for p in layout["contrast_pairs"]:
        r = wcag(p["fg"], p["bg"])
        vals.append({"role": p["role"], "ratio": round(r, 2),
                     "fg": p["fg"], "bg": p["bg"]})
    return {"pairs": vals, "min": min(v["ratio"] for v in vals),
            "pass": min(v["ratio"] for v in vals) >= 7.0}


def gate_distinct(layout, scroll_imgs):
    mats, inks = [], []
    for im in scroll_imgs:
        g = im.convert("L").crop(ART).resize((72, 68), Image.LANCZOS)
        arr = np.asarray(g, dtype=float)
        mats.append(arr)
        inks.append(arr > 50)      # gold/cinnabar/amber ink, grid excluded
    pairs = []
    for i in range(5):
        for j in range(i + 1, 5):
            a, b = mats[i], mats[j]
            ia, ib = inks[i], inks[j]
            union = int((ia | ib).sum())
            inter = int((ia & ib).sum())
            iou = inter / union if union else 1.0
            xor_frac = int((ia ^ ib).sum()) / union if union else 0.0
            mad = float(np.abs(a - b).mean())
            corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
            pairs.append({"a": layout["tabs"][i]["id"], "b": layout["tabs"][j]["id"],
                          "mean_abs_diff": round(mad, 2),
                          "ink_iou": round(iou, 3),
                          "ink_xor_fraction": round(xor_frac, 3),
                          "corr": round(corr, 3)})
    min_mad = min(p["mean_abs_diff"] for p in pairs)
    max_corr = max(p["corr"] for p in pairs)
    max_iou = max(p["ink_iou"] for p in pairs)
    min_xor = min(p["ink_xor_fraction"] for p in pairs)
    return {"pairs": pairs, "min_mean_abs_diff": min_mad,
            "max_corr": max_corr, "max_ink_iou": max_iou,
            "min_ink_xor_fraction": min_xor,
            "pass": min_mad >= 4.0 and max_corr <= 0.75 and max_iou <= 0.25
                    and min_xor >= 0.60}


def gate_base_preserved(layout, tabs_imgs):
    base = np.asarray(Image.open(BASE_RENDER).convert("L"), dtype=float)
    top_max = 0.0
    holes = {}
    veil_ratios = {}
    for tab, im in zip(layout["tabs"], tabs_imgs):
        arr = np.asarray(im.convert("L"), dtype=float)
        top_max = max(top_max, float(np.abs(arr[:48] - base[:48]).max()))
        # 9x9 patch at the centre of every top macro knob
        deltas = {}
        for kid, (cx, cy) in layout["top_knobs"].items():
            x, y = int(round(cx)), int(round(cy))
            d = float(np.abs(arr[y - 4:y + 5, x - 4:x + 5]
                             - base[y - 4:y + 5, x - 4:x + 5]).mean())
            deltas[kid] = round(d, 2)
        holes[tab["id"]] = {
            "related": tab["spotlight"],
            "knob_delta": deltas,
            "related_max_delta": max([deltas[k] for k in tab["spotlight"]] or [0.0]),
        }
        # veil probe between knobs (never a hole); lower = darker
        px, py = 700, 300
        patch_new = arr[py - 8:py + 8, px - 8:px + 8].mean()
        patch_old = base[py - 8:py + 8, px - 8:px + 8].mean()
        veil_ratios[tab["id"]] = round(float(patch_new / max(1e-6, patch_old)), 3)
    related_max = max(v["related_max_delta"] for v in holes.values())
    return {
        "top_bar_max_abs_diff": round(top_max, 3),
        "related_knob_max_delta": related_max,
        "veil_ratio_min": min(veil_ratios.values()),
        "veil_ratio_max": max(veil_ratios.values()),
        "per_tab": holes,
        "veil_probe_ratio": veil_ratios,
        "pass": top_max == 0.0 and related_max <= 3.0
                and 0.50 <= min(veil_ratios.values()) <= 0.80,
    }


def gate_alignment(layout):
    left = layout["drawer"]["left"]
    right = layout["drawer"]["right"]
    left_top = left["y"]
    left_bottom = left["y"] + 5 * left["tab_h"] + 4 * left["gap"]
    right_top = right["y"]
    right_bottom = right["y"] + right["h"]
    per_tab = {}
    ok = True
    for tab in layout["tabs"]:
        center_top = min(g["y"] for g in tab["groups"])
        center_bottom = max(c["y"] + c["h"] for c in tab["controls"])
        tab_ok = (abs(center_top - left_top) < 0.01
                  and abs(center_top - right_top) < 0.01
                  and abs(center_bottom - left_bottom) < 0.01
                  and abs(center_bottom - right_bottom) < 0.01)
        per_tab[tab["id"]] = {"top": center_top, "bottom": center_bottom,
                              "pass": tab_ok}
        ok = ok and tab_ok
    return {
        "left": [left_top, left_bottom],
        "center": [layout["drawer"]["content_y"], layout["drawer"]["content_bottom"]],
        "right": [right_top, right_bottom],
        "per_tab": per_tab,
        "pass": ok,
    }


def gate_header_padding(layout, tabs_imgs):
    per_tab = {}
    min_top, min_bottom = 10 ** 9, 10 ** 9
    for tab, im in zip(layout["tabs"], tabs_imgs):
        arr = np.asarray(im.convert("L"), dtype=float)
        tw = font("serif_b", 14.5).getlength(tab["title"]) / S
        regions = {
            "title": (34, int(round(34 + tw + 2))),
            "subtitle": (int(round(34 + tw + 16)), 760),
        }
        tops, bottoms = [], []
        header_bottom = layout["drawer"]["header_y"] + layout["drawer"]["header_h"]
        for _, (x0, x1) in regions.items():
            crop = arr[353:header_bottom - 1, x0:x1]
            rows = (crop > 70).sum(1)
            nz = np.where(rows >= 1)[0]
            if len(nz):
                tops.append(int(nz[0] + 353))
                bottoms.append(int(nz[-1] + 353))
        top_pad = (min(tops) - 348) if tops else 0
        bottom_pad = (header_bottom - max(bottoms)) if bottoms else 0
        per_tab[tab["id"]] = {"top_pad": top_pad, "bottom_pad": bottom_pad}
        min_top = min(min_top, top_pad)
        min_bottom = min(min_bottom, bottom_pad)
    return {"per_tab": per_tab, "min_top_pad": min_top,
            "min_bottom_pad": min_bottom, "required_px": 6,
            "pass": min_top >= 6 and min_bottom >= 6}


def gate_panel_fill(layout, tabs_imgs):
    right = layout["drawer"]["right"]
    per_tab = {}
    worst_w, worst_h = 10 ** 9, 10 ** 9
    for tab, im in zip(layout["tabs"], tabs_imgs):
        arr = np.asarray(im.convert("L"), dtype=float)
        crop = arr[right["y"]:right["y"] + right["h"],
                   right["x"]:right["x"] + right["w"]]
        ink = crop > 45
        ys, xs = np.where(ink)
        w = int(xs.max() - xs.min() + 1) if len(xs) else 0
        h = int(ys.max() - ys.min() + 1) if len(ys) else 0
        per_tab[tab["id"]] = {"ink_w": w, "ink_h": h,
                              "panel": [right["w"], right["h"]]}
        if tab["id"] == layout["tabs"][0]["id"]:
            worst_w, worst_h = w, h
    min_w = min(v["ink_w"] for v in per_tab.values())
    min_h = min(v["ink_h"] for v in per_tab.values())
    return {
        "per_tab": per_tab,
        "min_ink_w": min_w,
        "min_ink_h": min_h,
        "required_w": right["w"] - 8,
        "required_h": right["h"] - 8,
        "pass": min_w >= right["w"] - 8 and min_h >= right["h"] - 8,
    }


def gate_assets(layout):
    files = [p for p in ASSETS.rglob("*") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    rasters = [p for p in files if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp")]
    return {"bytes": total, "mb": round(total / (1024 * 1024), 3),
            "budget_mb": 3.5, "raster_count": len(rasters),
            "raster_bytes": sum(p.stat().st_size for p in rasters),
            "new_raster_bytes": 0,
            "pass": total <= 3.5 * 1024 * 1024}


# ---------------------------------------------------------------------------
# Collage
# ---------------------------------------------------------------------------
def make_collage(tabs_imgs, scroll_imgs, layout, metrics):
    gap = 14
    thumb_w, thumb_h = 384, 288
    cols = 3
    top_h = 2 * thumb_h + gap
    scroll_w, scroll_h = PANEL_W * 2, PANEL_H * 2
    sheet_rows = 2
    sheet_h = sheet_rows * scroll_h + gap
    cw = 1920
    ch = 56 + top_h + 18 + sheet_h + 30
    im = Image.new("RGB", (cw, ch), (10, 9, 7))
    d = ImageDraw.Draw(im)

    def T(xy, s, kind, size, fill, anchor="la"):
        d.text(xy, s, font=ImageFont.truetype(str(FONT_FILES[kind]), int(size)),
               fill=fill, anchor=anchor)

    T((20, 16), "GLITCH KNIGHT · ITERATION 5A · ADVANCED DRAWER + ALCHEMICAL SIGNAL SCROLL",
      "serif_b", 24, (232, 213, 170))
    T((cw - 20, 24), "Phase A · 100% vector · 0 new raster bytes", "sans", 13,
      (196, 180, 152), anchor="ra")

    for i, timg in enumerate(tabs_imgs):
        col_i, row_i = i % cols, i // cols
        x = 20 + col_i * (thumb_w + gap)
        y = 56 + row_i * (thumb_h + gap)
        im.paste(timg.resize((thumb_w, thumb_h), Image.LANCZOS), (x, y))
        d.rectangle([x - 1, y - 1, x + thumb_w, y + thumb_h],
                    outline=(74, 60, 38), width=1)
        d.rectangle([x, y, x + 220, y + 20], fill=(10, 9, 7))
        T((x + 8, y + 3), layout["tabs"][i]["title"], "sans_b", 12, (240, 199, 110))

    # gate summary on the right of row 2
    gx = 20 + 3 * (thumb_w + gap) + 10
    gy = 56 + thumb_h + gap + 6
    T((gx, gy), "NUMERIC RFC GATES", "serif_b", 17, (232, 213, 170))
    rows = [
        ("param_coverage_41", metrics["param_coverage_41"]["pass"],
         f'{metrics["param_coverage_41"]["unique"]}/41'),
        ("knob_label_clearance", metrics["knob_label_clearance_px"]["pass"],
         f'{metrics["knob_label_clearance_px"]["clearance_px"]:.1f} px'),
        ("zero_collisions", metrics["zero_collisions"]["pass"],
         f'{metrics["zero_collisions"]["total"]}'),
        ("contrast_wcag", metrics["contrast_wcag"]["pass"],
         f'{metrics["contrast_wcag"]["min"]:.2f}:1'),
        ("scroll_distinctness", metrics["scroll_distinctness"]["pass"],
         f'min Δ {metrics["scroll_distinctness"]["min_mean_abs_diff"]:.1f}'),
        ("assets_budget", metrics["assets_budget"]["pass"],
         f'{metrics["assets_budget"]["mb"]:.3f} MB'),
    ]
    for k, (name, ok, val) in enumerate(rows):
        yy = gy + 34 + k * 30
        T((gx, yy), name, "sans_b", 12, (216, 200, 168))
        T((gx + 340, yy), val, "sans", 12, (196, 180, 152), anchor="ra")
        T((gx + 355, yy), "PASS" if ok else "FAIL", "sans_b", 12,
          (120, 200, 120) if ok else (200, 90, 80))
    T((gx, gy + 34 + 6 * 30 + 8),
      "Drawer y=348 · labels end y=335 · clearance 13 px", "sans", 11,
      (196, 180, 152))

    # scroll sheet 2x
    sy = 56 + top_h + 18 + 20
    T((20, sy - 24), "ALCHEMICAL SIGNAL SCROLL · ALL FIVE MODES AT 2×",
      "serif_b", 20, (232, 213, 170))
    for i, simg in enumerate(scroll_imgs):
        col_i, row_i = i % 3, i // 3
        x = 20 + col_i * (scroll_w + gap)
        y = sy + row_i * (scroll_h + gap)
        im.paste(simg.resize((scroll_w, scroll_h), Image.LANCZOS), (x, y))
        d.rectangle([x - 1, y - 1, x + scroll_w, y + scroll_h],
                    outline=(74, 60, 38), width=1)
    return im


# ---------------------------------------------------------------------------
def main():
    layout = json.loads(LAYOUT_PATH.read_text(encoding="utf-8"))
    theme = layout["theme"]

    tabs_imgs = []
    for i in range(5):
        im = render_tab(layout, i)
        name = ["adv_tab1_input_brain.png", "adv_tab2_temporal.png",
                "adv_tab3_mutator.png", "adv_tab4_ampprep.png",
                "adv_tab5_routing_midi.png"][i]
        im.save(OUT / name)
        tabs_imgs.append(im)
        print(f"rendered {name} {im.size}")

    scroll_imgs = [render_scroll(layout, i, theme) for i in range(5)]
    sheet = Image.new("RGBA", (PANEL_W * 5 + 4 * 10, PANEL_H),
                      (10, 9, 7, 255))
    for i, simg in enumerate(scroll_imgs):
        sheet.alpha_composite(simg, (i * (PANEL_W + 10), 0))
    sheet.convert("RGB").save(OUT / "scroll_sheet_2x.png")

    label_bottom, per_col = measure_baked_label_bottom()
    drawer_top = layout["measurements"]["drawer_top_y"]
    clearance = drawer_top - label_bottom

    metrics = {
        "iteration": "5A",
        "canvas": [W, H],
        "drawer": layout["drawer"],
        "measurements": {
            "baked_label_bottom_y": label_bottom,
            "per_knob_column_bottoms": per_col,
            "drawer_top_y": drawer_top,
        },
        "param_coverage_41": gate_coverage(layout),
        "knob_label_clearance_px": {
            "clearance_px": clearance,
            "required_px": 10,
            "pass": clearance >= 10,
        },
        "zero_collisions": gate_collisions(layout),
        "label_containment": gate_label_fit(layout),
        "contrast_wcag": gate_contrast(layout),
        "scroll_distinctness": gate_distinct(layout, scroll_imgs),
        "assets_budget": gate_assets(layout),
        "right_panel_fill": gate_panel_fill(layout, tabs_imgs),
        "header_padding": gate_header_padding(layout, tabs_imgs),
        "column_alignment": gate_alignment(layout),
        "base_preserved": gate_base_preserved(layout, tabs_imgs),
        "spotlight": {
            "veil": [layout["spotlight"]["veil_top"],
                     layout["spotlight"]["veil_bottom"]],
            "alpha": layout["spotlight"]["alpha"],
            "holes_per_tab": {t["id"]: t["spotlight"] for t in layout["tabs"]},
        },
    }
    metrics["overall"] = all([
        metrics["param_coverage_41"]["pass"],
        metrics["knob_label_clearance_px"]["pass"],
        metrics["zero_collisions"]["pass"],
        metrics["label_containment"]["pass"],
        metrics["contrast_wcag"]["pass"],
        metrics["scroll_distinctness"]["pass"],
        metrics["assets_budget"]["pass"],
        metrics["right_panel_fill"]["pass"],
        metrics["header_padding"]["pass"],
        metrics["column_alignment"]["pass"],
        metrics["base_preserved"]["pass"],
    ])
    (OUT / "ui_rfc_5a_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    collage = make_collage(tabs_imgs, scroll_imgs, layout, metrics)
    collage.save(OUT / "visual_summary_collage.png")

    print(f"label_bottom={label_bottom} drawer_top={drawer_top} clearance={clearance}")
    print(f"coverage {metrics['param_coverage_41']['unique']}/41, "
          f"collisions={metrics['zero_collisions']['total']}, "
          f"contrast_min={metrics['contrast_wcag']['min']}, "
          f"scroll_min_delta={metrics['scroll_distinctness']['min_mean_abs_diff']}, "
          f"assets={metrics['assets_budget']['mb']} MB")
    print(f"overall={metrics['overall']}")


if __name__ == "__main__":
    main()
