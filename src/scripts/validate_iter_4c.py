#!/usr/bin/env python3
"""Iteration 4C acceptance suite - strictly numeric, no vision.

Covers:
  1. UTF-8 source audit (raw non-ASCII / un-wrapped escapes in src/).
  2. ORDER + white-knob rotation probes rendered at 6x.
  3. Footswitch pressed gap check (no new near-black pixels under the cap arc).
  4. Top bar (A>B copy direction, Mix Lock sprites, meter ballistics/labels),
     logo hover and the rich About overlay.
  5. Assets budget.
  6. DSP regression smoke (null / silence / phase comb / RTF).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import validate_iter_3b as V
import validate_iter_3c as V3

CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
PLOTS = ROOT / "docs" / "reports" / "iter_4C_plots"
TESTS = ROOT / "data" / "test_inputs"
TMP = ROOT / ".temp" / "iter_4C"
for p in (PLOTS, TMP):
    p.mkdir(parents=True, exist_ok=True)

V.CLI = CLI
V.DATA = TMP
V.TMP = TMP
V.PLOTS = PLOTS
V3.V.CLI = CLI
V3.CLI = CLI
V3.DATA = TMP
V3.TMP = TMP
V3.PLOTS = PLOTS

LAYOUT = json.loads((ROOT / "assets" / "layout.json").read_text())
EPS = 1e-12

DEFAULT = PLOTS / "ui_4c_default_100.png"
ACTIVE = PLOTS / "ui_4c_active_100.png"
AB_A = PLOTS / "ui_4c_ab_a.png"
AB_B = PLOTS / "ui_4c_ab_b.png"
TOPBAR = PLOTS / "ui_4c_topbar_open_100.png"
ABOUT = PLOTS / "ui_4c_about_100.png"
FOOT_REL = PLOTS / "ui_4c_footswitch_released.png"
FOOT_PRS = PLOTS / "ui_4c_footswitch_pressed.png"


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float64)


def lum(img: np.ndarray) -> np.ndarray:
    return img.mean(axis=2)


def control(cid: str) -> dict:
    return next(c for c in LAYOUT["controls"] if c["id"] == cid)


def bilinear(img: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    x0 = np.floor(xs).astype(int)
    y0 = np.floor(ys).astype(int)
    fx = xs - x0
    fy = ys - y0
    h, w = img.shape
    x1 = np.clip(x0 + 1, 0, w - 1)
    y1 = np.clip(y0 + 1, 0, h - 1)
    x0 = np.clip(x0, 0, w - 1)
    y0 = np.clip(y0, 0, h - 1)
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x1] * fx * (1 - fy)
            + img[y1, x0] * (1 - fx) * fy + img[y1, x1] * fx * fy)


def tick_angle(img: np.ndarray, cx: float, cy: float, radius: float,
               lo: float, hi: float, sign: float) -> float:
    """Angular position of the narrow pointer (bright for ORDER, dark for white)."""
    ang = np.linspace(0.0, 360.0, 1440, endpoint=False)
    rad = np.linspace(lo * radius, hi * radius, 30)
    aa, rr = np.meshgrid(np.radians(ang), rad, indexing="ij")
    xs = cx + rr * np.sin(aa)
    ys = cy - rr * np.cos(aa)
    profile = bilinear(img, xs, ys).mean(axis=1)
    smooth = ndi.median_filter(profile, size=121, mode="wrap")
    residual = sign * (profile - smooth)
    k = int(np.argmax(residual))
    n = len(residual)
    a, b, c = residual[(k - 1) % n], residual[k], residual[(k + 1) % n]
    den = a - 2 * b + c
    off = 0.5 * (a - c) / den if abs(den) > 1e-9 else 0.0
    return float((ang[k] + off * 0.25) % 360.0)


def angular_error(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


# ---------------------------------------------------------------------------
# 1. UTF-8 source audit
# ---------------------------------------------------------------------------
def gate_utf8() -> dict:
    bad = []
    for p in sorted((ROOT / "src").rglob("*")):
        if p.suffix.lower() not in (".cpp", ".h", ".hpp", ".c", ".cc"):
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if any(ord(ch) > 127 for ch in line):
                bad.append({"file": str(p.relative_to(ROOT)), "line": i,
                            "kind": "raw-non-ascii"})
            if re.search(r"\\x(?:c2|e2|ef|f0)", line) and "fromUTF8" not in line:
                bad.append({"file": str(p.relative_to(ROOT)), "line": i,
                            "kind": "utf8-escape-without-fromUTF8"})
    return {"violations": bad[:20], "count": len(bad), "pass": len(bad) == 0}


# ---------------------------------------------------------------------------
# 2. rotation probes
# ---------------------------------------------------------------------------
def asset_base_angle(name: str, sign: float) -> float:
    a = np.asarray(Image.open(ROOT / "assets" / name).convert("RGB")).astype(np.float64)
    g = a.mean(axis=2)
    return tick_angle(g, g.shape[1] / 2.0, g.shape[0] / 2.0, 230.4, 0.30, 0.72, sign)


def gate_rotation() -> dict:
    black_base = asset_base_angle("knob_black.png", 1.0)
    white_base = asset_base_angle("knob_white.png", -1.0)

    order_target = [-1.82, -61.02, 61.61, -120.29, 123.87]   # APVTS index order
    R_order = control("CORE_ORDER")["visual_diameter_canvas"] * 6.0 / 2.0
    order_rows = []
    order_ok = True
    for i in range(5):
        img = load(PLOTS / f"probe_order_{i}.png").mean(axis=2)
        got = tick_angle(img, img.shape[1] / 2.0, img.shape[0] / 2.0, R_order, 0.35, 0.88, 1.0)
        expected = (order_target[i] + black_base) % 360.0
        err = angular_error(got, expected)
        order_rows.append({"index": i, "measured_deg": round(got, 2),
                           "expected_deg": round(expected, 2), "err_deg": round(err, 2),
                           "pass": bool(err < 3.0)})
        order_ok = order_ok and err < 3.0

    R_knob = control("CORE_WRATH")["visual_diameter_canvas"] * 6.0 / 2.0
    knob_rows = []
    knob_ok = True
    for pct in (0, 50, 100):
        img = load(PLOTS / f"probe_knob_{pct}.png").mean(axis=2)
        got = tick_angle(img, img.shape[1] / 2.0, img.shape[0] / 2.0, R_knob, 0.25, 0.70, -1.0)
        expected = (-135.0 + 135.0 * pct / 50.0 + white_base) % 360.0
        err = angular_error(got, expected)
        knob_rows.append({"norm": pct / 100.0, "measured_deg": round(got, 2),
                          "expected_deg": round(expected, 2), "err_deg": round(err, 2),
                          "pass": bool(err < 3.0)})
        knob_ok = knob_ok and err < 3.0

    barrier_rows = []
    barrier_ok = True
    for tag, idx in (("lo", 3), ("hi", 4)):
        img = load(PLOTS / f"probe_order_barrier_{tag}.png").mean(axis=2)
        got = tick_angle(img, img.shape[1] / 2.0, img.shape[0] / 2.0, R_order, 0.35, 0.88, 1.0)
        expected = (order_target[idx] + black_base) % 360.0
        err = angular_error(got, expected)
        barrier_rows.append({"barrier": tag, "apvts_index": idx,
                             "measured_deg": round(got, 2),
                             "expected_deg": round(expected, 2),
                             "err_deg": round(err, 2), "pass": bool(err < 3.0)})
        barrier_ok = barrier_ok and err < 3.0

    header = (ROOT / "src" / "ui" / "order_rotary_switch.h").read_text()
    plate_ok = "plateOrder[5] = { 3, 1, 0, 2, 4 }" in header

    return {"black_base_deg": round(black_base, 2),
            "white_base_deg": round(white_base, 2),
            "order": order_rows, "knobs": knob_rows, "barriers": barrier_rows,
            "plate_order": "3,1,0,2,4", "plate_order_ok": bool(plate_ok),
            "pass": bool(order_ok and knob_ok and barrier_ok and plate_ok)}


# ---------------------------------------------------------------------------
# 3. footswitch gap
# ---------------------------------------------------------------------------
def gate_footswitch_gap() -> dict:
    rel = lum(load(FOOT_REL))
    prs = lum(load(FOOT_PRS))
    c = control("CORE_SIEGE")
    cx, cy = c["canvas"]
    base_r = c["visual_diameter_canvas"] / 2.0

    yy, xx = np.mgrid[0:rel.shape[0], 0:rel.shape[1]]
    dx = xx - cx
    dy = yy - cy
    rr = np.hypot(dx, dy)
    ang = (np.degrees(np.arctan2(dx, -dy))) % 360.0
    upper = np.abs(((ang + 180.0) % 360.0) - 180.0) < 78.0
    roi = upper & (rr > base_r * 0.32) & (rr < base_r * 0.98)

    rel_dark = int((rel[roi] < 18.0).sum())
    prs_dark = int((prs[roi] < 18.0).sum())
    new_dark = int(((prs < 18.0) & ~(rel < 18.0) & roi).sum())

    # Cap must still travel down and darken, so the check is not vacuous.
    mean_rel = float(rel[roi].mean())
    mean_prs = float(prs[roi].mean())

    return {"roi_px": int(roi.sum()), "released_dark": rel_dark,
            "pressed_dark": prs_dark, "new_dark": new_dark,
            "mean_lum_released": round(mean_rel, 2),
            "mean_lum_pressed": round(mean_prs, 2),
            "visual_ratio": round(c["button_to_base_ratio"], 4),
            "pass": bool(new_dark == 0 and prs_dark == 0 and mean_prs < mean_rel - 5.0)}


# ---------------------------------------------------------------------------
# 4. top bar / meters / about
# ---------------------------------------------------------------------------
def region_stats(img: np.ndarray, box) -> tuple[float, float]:
    x0, y0, x1, y1 = box
    r = img[y0:y1, x0:x1]
    return float(r.mean()), float(r.max())


def gate_topbar_about() -> dict:
    d = load(DEFAULT)
    t = load(TOPBAR)
    a = load(ACTIVE)
    aa_img = load(AB_A)
    ab_img = load(AB_B)
    q = load(ABOUT)

    # logo hover
    logo_box = (12, 10, 158, 38)
    logo_diff = float(np.abs(d[10:38, 12:158] - t[10:38, 12:158]).mean())
    hover_lum = float(lum(t[10:38, 12:158]).mean())
    base_lum = float(lum(d[10:38, 12:158]).mean())

    # preset dropdown preview (dark card + readable rows)
    preview = lum(t[46:190, 322:506])
    preview_text = int((preview > 120.0).sum())

    # A>B copy chevron direction
    copy_a = lum(aa_img[10:38, 255:263])
    copy_b = lum(ab_img[10:38, 255:263])
    def direction(m: np.ndarray) -> int:
        # Chevron apex side: the narrow end of the bright strokes.
        cols = [x for x in range(m.shape[1]) if np.any(m[:, x] > 95.0)]
        if len(cols) < 3:
            return 0
        def span(x):
            rows = np.nonzero(m[:, x] > 95.0)[0]
            return rows.max() - rows.min() if rows.size else 0
        l = span(cols[0])
        r = span(cols[-1])
        return 1 if l > r else (-1 if r > l else 0)
    dir_a = direction(copy_a)
    dir_b = direction(copy_b)
    copy_diff = float(np.abs(copy_a - copy_b).mean())

    # A / B slot highlight
    a_slot = float(lum(aa_img[10:38, 238:254]).mean())
    b_slot_a = float(lum(aa_img[10:38, 268:282]).mean())
    a_slot_b = float(lum(ab_img[10:38, 238:254]).mean())
    b_slot = float(lum(ab_img[10:38, 268:282]).mean())

    # Mix Lock sprites
    lock_default = float(lum(d[10:38, 732:754]).mean())
    lock_active = float(lum(a[10:38, 732:754]).mean())

    # meters: fill extent per row and label centring
    meter = next(e for e in LAYOUT["top_bar"]["elements"] if e["id"] == "meter")
    mx, my, mw, mh = (int(meter[k]) for k in ("x", "y", "w", "h"))
    reg = d[my:my + mh, mx:mx + mw]
    sat = reg.max(axis=2) - reg.min(axis=2)
    rows = {}
    label_offsets = {}
    for i, name in enumerate(("IN", "OUT")):
        y = 6 + i * 10
        band = sat[y:y + 6]
        cols = np.nonzero((band > 40).sum(axis=0) > 2)[0]
        rows[name] = int(cols.max()) if cols.size else 0
        # label column 3..16, find text rows
        lab = lum(reg[y:y + 6, 3:17])
        rr = np.nonzero((lab > 90).sum(axis=1) > 0)[0]
        label_offsets[name] = round(float(rr.mean() - 2.5), 2) if rr.size else 99.0
    fill_ratio = rows["IN"] / max(1, rows["OUT"])

    # preset elision: text must stop well before the star / chevron
    elide_img = lum(load(PLOTS / "ui_4c_preset_elide.png"))
    pre = elide_img[10:38, 322:506]
    text_cols = [x for x in range(0, 145) if np.any(pre[:, x] > 110.0)]
    gap_cols = [x for x in range(147, 153) if np.any(pre[:, x] > 110.0)]
    star_px = int((pre[:, 148:165] > 110.0).sum())
    elide_text_px = int((pre[:, :145] > 110.0).sum())

    # copy flash: moving spark between A and B
    base_ab = load(PLOTS / "ui_4c_ab_a.png")
    flash_ab = load(PLOTS / "ui_4c_copy_flash_ab.png")
    flash_ba = load(PLOTS / "ui_4c_copy_flash_ba.png")
    d_ab = np.abs(flash_ab - base_ab).mean(axis=2)[10:38, 238:282]
    d_ba = np.abs(flash_ba - base_ab).mean(axis=2)[10:38, 238:282]

    def centroid_x(m: np.ndarray) -> float:
        w = np.clip(m - 40.0, 0, None)
        if w.sum() <= 0:
            return 0.0
        yy, xx = np.mgrid[0:m.shape[0], 0:m.shape[1]]
        return float((xx * w).sum() / w.sum()) + 238.0

    flash_count = int((d_ab > 10.0).sum())
    flash_x_ab = centroid_x(d_ab)
    flash_x_ba = centroid_x(d_ba)

    # About banner and content
    card = q[int(q.shape[0] * 0.5) - 220:int(q.shape[0] * 0.5) + 220,
             int(q.shape[1] * 0.5) - 330:int(q.shape[1] * 0.5) + 330]
    banner_var = float(lum(card[20:150]).std())
    about_text = int((lum(card) > 140.0).sum())
    about_ratio = float(q.mean() / max(1e-6, d.mean()))

    checks = {
        "logo_hover_diff": round(logo_diff, 2),
        "logo_hover_lum_gain": round(hover_lum - base_lum, 2),
        "preview_text_px": preview_text,
        "copy_direction_a": dir_a, "copy_direction_b": dir_b,
        "copy_diff": round(copy_diff, 2),
        "slot_a_lum_a": round(a_slot, 2), "slot_b_lum_a": round(b_slot_a, 2),
        "slot_a_lum_b": round(a_slot_b, 2), "slot_b_lum_b": round(b_slot, 2),
        "lock_lum_default": round(lock_default, 2),
        "lock_lum_active": round(lock_active, 2),
        "meter_extent_in": rows["IN"], "meter_extent_out": rows["OUT"],
        "meter_fill_ratio": round(fill_ratio, 3),
        "meter_label_offset_in": label_offsets["IN"],
        "meter_label_offset_out": label_offsets["OUT"],
        "about_banner_variance": round(banner_var, 1),
        "about_text_px": about_text,
        "about_brightness_ratio": round(about_ratio, 3),
        "elide_text_px": elide_text_px,
        "elide_text_max_x": (322 + text_cols[-1]) if text_cols else 0,
        "elide_gap_cols": len(gap_cols),
        "elide_star_px": star_px,
        "copy_flash_px": flash_count,
        "copy_flash_x_ab": round(flash_x_ab, 1),
        "copy_flash_x_ba": round(flash_x_ba, 1),
    }

    ok = (logo_diff > 8.0 and hover_lum > base_lum + 5.0
          and preview_text > 300
          and dir_a > 0 and dir_b < 0 and copy_diff > 8.0
          and abs(a_slot - b_slot_a) > 8.0 and abs(a_slot_b - b_slot) > 8.0
          and abs(lock_active - lock_default) > 6.0
          and 0.75 < fill_ratio < 0.98
          and abs(label_offsets["IN"]) <= 1.0 and abs(label_offsets["OUT"]) <= 1.0
          and banner_var > 20.0 and about_text > 1200 and about_ratio < 0.55
          and elide_text_px > 150 and text_cols and (322 + text_cols[-1]) <= 466
          and len(gap_cols) == 0 and star_px > 3
          and flash_count > 300 and flash_x_ba > flash_x_ab + 5.0)
    return {"rows": checks, "pass": bool(ok)}


# ---------------------------------------------------------------------------
# 4b. undo transaction granularity
# ---------------------------------------------------------------------------
def gate_undo() -> dict:
    import subprocess
    tool = ROOT / "build_linux" / "gk_ui_snapshot_artefacts" / "Release" / "gk_ui_snapshot"
    proc = subprocess.run([str(tool), str(TMP), "--undo-test"],
                          capture_output=True, text=True, timeout=120)
    line = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    ok = proc.returncode == 0 and "pass=true" in line
    return {"returncode": proc.returncode, "output": line, "pass": bool(ok)}


# ---------------------------------------------------------------------------
# 5. assets budget
# ---------------------------------------------------------------------------
def gate_assets() -> dict:
    total = sum(p.stat().st_size for p in (ROOT / "assets").iterdir()
                if p.is_file() and p.name != "layout.json")
    return {"bytes": total, "mb": round(total / 1024 / 1024, 3),
            "budget_mb": 3.5, "pass": bool(total <= int(3.5 * 1024 * 1024))}


# ---------------------------------------------------------------------------
# 6. DSP smoke
# ---------------------------------------------------------------------------
def gate_dsp() -> dict:
    null = V.run_cli("4c_null", TESTS / "probe_delta.wav", {"CORE_ENGAGE": 0})
    null_ok = (null.get("returncode") == 0 and null.get("max_abs_diff") == 0.0
               and null.get("non_finite_samples") == 0)

    sil = V.run_cli("4c_silence", TESTS / "probe_silence_2s.wav",
                    {"CORE_ENGAGE": 1, "CORE_WRATH": 1, "CORE_ORDER": 4},
                    sweep="CORE_WRATH=0:1")
    sil_ok = (sil.get("returncode") == 0
              and sil.get("output_peak_dbfs", 0.0) < -120.0
              and sil.get("non_finite_samples") == 0)

    phase = V3.gate_a_phase()

    import soundfile as sf
    sr = 96000
    tt = np.arange(int(4.0 * sr)) / float(sr)
    rtf_probe = TMP / "rtf_probe_96k.wav"
    sf.write(rtf_probe, 0.05 * np.sin(2.0 * np.pi * 440.0 * tt), sr, subtype="PCM_24")
    cpu = V.run_cli("4c_rtf", rtf_probe,
                    {"CORE_ENGAGE": 1, "CORE_ORDER": 4, "CORE_WRATH": 0.8},
                    sr=96000, tail=0.3)
    rtf = float(cpu.get("rtf", 999.0))
    cpu_ok = cpu.get("returncode") == 0 and rtf < 0.025

    rows = {
        "null": {"max_abs_diff": null.get("max_abs_diff"),
                 "non_finite": null.get("non_finite_samples"), "pass": bool(null_ok)},
        "silence_sweep": {"peak_dbfs": sil.get("output_peak_dbfs"),
                          "non_finite": sil.get("non_finite_samples"), "pass": bool(sil_ok)},
        "phase_comb": {"max_ripple_db": max(v["max_ripple_db"] for v in phase["drives"].values()),
                       "pass": bool(phase["pass"])},
        "cpu_rtf_96k": {"rtf": round(rtf, 5), "pass": bool(cpu_ok)},
    }
    return {"rows": rows, "pass": all(r["pass"] for r in rows.values())}


# ---------------------------------------------------------------------------
# collage
# ---------------------------------------------------------------------------
def build_collage() -> None:
    d = Image.open(DEFAULT).convert("RGB")
    t = Image.open(TOPBAR).convert("RGB")
    q = Image.open(ABOUT).convert("RGB")
    rel = Image.open(FOOT_REL).convert("RGB")
    prs = Image.open(FOOT_PRS).convert("RGB")
    elide = Image.open(PLOTS / "ui_4c_preset_elide.png").convert("RGB")
    flash_ab = Image.open(PLOTS / "ui_4c_copy_flash_ab.png").convert("RGB")
    flash_ba = Image.open(PLOTS / "ui_4c_copy_flash_ba.png").convert("RGB")
    siege = control("CORE_SIEGE")

    def crop(img, cx, cy, half):
        return img.crop((int(cx - half), int(cy - half), int(cx + half), int(cy + half)))

    W = 1920
    margin = 14
    canvas_h = 1660
    collage = Image.new("RGB", (W, canvas_h), (24, 22, 19))
    draw = ImageDraw.Draw(collage)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    except Exception:
        font = ImageFont.load_default()

    def label(text, x, y):
        draw.text((x, y), text, fill=(232, 213, 170), font=font)

    y = margin
    label("4C default (fixed knobs, ORDER I, sans chrome)", margin, y)
    y += 24
    collage.paste(d.resize((768, 576), Image.LANCZOS), (margin, y))

    label("ORDER: I / II / III / IV / V probes (6x)", margin + 800, y)
    oy = y + 26
    for i in range(5):
        probe = Image.open(PLOTS / f"probe_order_{i}.png").convert("RGB").resize((120, 120), Image.LANCZOS)
        collage.paste(probe, (margin + 800 + i * 126, oy))
    label("white knob: 0.0 / 0.5 / 1.0", margin + 800, oy + 126)
    for i, pct in enumerate((0, 50, 100)):
        probe = Image.open(PLOTS / f"probe_knob_{pct}.png").convert("RGB").resize((120, 120), Image.LANCZOS)
        collage.paste(probe, (margin + 800 + i * 126, oy + 150))

    y = 620
    label("Top bar 2x: logo hover + preset dropdown (new sans, no mojibake)", margin, y)
    y += 24
    collage.paste(t.crop((0, 0, 960, 190)).resize((1280, 253), Image.LANCZOS), (margin, y))

    y = 905
    label("SIEGE RELEASED (3x)", margin, y)
    label("SIEGE PRESSED (3x)", margin + 320, y)
    label("About overlay: banner, lore, tech block", margin + 680, y)
    y += 24
    collage.paste(crop(rel, siege["canvas"][0], siege["canvas"][1], 48).resize((300, 300), Image.LANCZOS),
                  (margin, y))
    collage.paste(crop(prs, siege["canvas"][0], siege["canvas"][1], 48).resize((300, 300), Image.LANCZOS),
                  (margin + 320, y))
    collage.paste(q.crop((150, 120, 810, 600)).resize((660, 480), Image.LANCZOS),
                  (margin + 680, y))

    y = 1417
    label("Preset elision: first chars + ellipsis, star untouched", margin, y)
    label("A->B copy spark (4x)", margin + 700, y)
    label("B->A copy spark (4x)", margin + 900, y)
    y += 24
    collage.paste(elide.crop((300, 0, 580, 60)).resize((560, 120), Image.LANCZOS), (margin, y))
    collage.paste(flash_ab.crop((238, 0, 282, 48)).resize((176, 192), Image.LANCZOS),
                  (margin + 700, y))
    collage.paste(flash_ba.crop((238, 0, 282, 48)).resize((176, 192), Image.LANCZOS),
                  (margin + 900, y))

    collage.save(PLOTS / "visual_summary_collage.png")

    # dedicated 2x top-bar artefact
    t.crop((0, 0, 960, 190)).resize((1920, 380), Image.LANCZOS).save(PLOTS / "top_bar_2x.png")


# ---------------------------------------------------------------------------
def main() -> int:
    gates = {
        "utf8_source_audit": gate_utf8(),
        "rotation_order_knobs": gate_rotation(),
        "footswitch_pressed_gap": gate_footswitch_gap(),
        "top_bar_meters_about": gate_topbar_about(),
        "undo_transactions": gate_undo(),
        "assets_budget": gate_assets(),
        "dsp_regression": gate_dsp(),
    }

    build_collage()

    report = {
        "assets_mb": gates["assets_budget"]["mb"],
        "gates": {k: bool(v["pass"]) for k, v in gates.items()},
        "details": gates,
        "overall_pass": all(v["pass"] for v in gates.values()),
    }
    (PLOTS / "ui_4c_metrics.json").write_text(json.dumps(report, indent=2))

    for k, v in gates.items():
        print(f"{k:24s} {'PASS' if v['pass'] else 'FAIL'}")
    print("overall", report["overall_pass"])
    return 0 if report["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
