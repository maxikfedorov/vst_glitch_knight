#!/usr/bin/env python3
"""Iteration 4B acceptance suite.

Two independent halves:

1. UI Pixel Audit - strictly numeric inspection of the five
   ``gk_ui_snapshot`` renders (sizes, LED halo isotropy, state deltas,
   top-bar darkness/meters, About overlay, layout scaling, knob drift).
2. DSP regression smoke - key 3C gates re-run through ``gk_cli`` to prove the
   new UI/telemetry did not disturb the audio engine.

No image is ever loaded into an LLM: everything is Pillow/numpy.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import validate_iter_3b as V
import validate_iter_3c as V3

CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
PLOTS = ROOT / "docs" / "reports" / "iter_4B_plots"
TESTS = ROOT / "data" / "test_inputs"
TMP = ROOT / ".temp" / "iter_4B"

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

DEFAULT = PLOTS / "ui_4b_default_100.png"
ACTIVE = PLOTS / "ui_4b_active_siege_100.png"
ABOUT = PLOTS / "ui_4b_about_100.png"
S85 = PLOTS / "ui_4b_scale_85.png"
S150 = PLOTS / "ui_4b_scale_150.png"


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float64)


def lum(img: np.ndarray) -> np.ndarray:
    return img.mean(axis=2)


def lumats(x: np.ndarray, y: np.ndarray, w: int, h: int) -> np.ndarray:
    return np.asarray(Image.fromarray(x.astype(np.uint8)).resize((w, h), Image.LANCZOS)).astype(
        np.float64
    )


def control(cid: str) -> dict:
    return next(c for c in LAYOUT["controls"] if c["id"] == cid)


# ---------------------------------------------------------------------------
# 1. sizes
# ---------------------------------------------------------------------------
def gate_sizes() -> dict:
    expected = {
        DEFAULT.name: (960, 720),
        ACTIVE.name: (960, 720),
        ABOUT.name: (960, 720),
        S85.name: (816, 612),
        S150.name: (1440, 1080),
    }
    rows = {}
    ok = True
    for name, (w, h) in expected.items():
        im = Image.open(PLOTS / name)
        rows[name] = {"size": list(im.size), "expected": [w, h], "pass": im.size == (w, h)}
        ok = ok and rows[name]["pass"]
    return {"rows": rows, "pass": ok}


# ---------------------------------------------------------------------------
# 2. LED halo isotropy / no square edge
# ---------------------------------------------------------------------------
def gate_leds() -> dict:
    d = load(DEFAULT)
    a = load(ACTIVE)
    diff = np.abs(d - a).mean(axis=2)

    rows = {}
    ok = True
    for led in LAYOUT["leds"]:
        cx, cy = int(led["canvas"][0]), int(led["canvas"][1])
        r = led["r_lens_canvas"]
        R = led["glow_radius_canvas"]

        y0, y1 = cy - int(R) - 2, cy + int(R) + 3
        x0, x1 = cx - int(R) - 2, cx + int(R) + 3
        box = diff[y0:y1, x0:x1]
        yy, xx = np.mgrid[y0:y1, x0:x1]
        rr = np.hypot(xx - cx, yy - cy)

        # Upper hemisphere only: the SIEGE glow intentionally overlaps the
        # footswitch below the lens, so that half cannot isolate LED-only deltas.
        upper = yy <= cy - 2
        ring = lambda k: box[upper & (rr >= k * r - 1.2) & (rr < k * r + 1.2)]

        d_in = float(ring(0.8).mean())
        d_mid = float(ring(1.5).mean())
        d_edge = float(ring(2.85).mean())
        d_out = float(ring(3.0).mean())

        # Angular isotropy at 1.5 r: coefficient of variation around the ring.
        ang = (np.degrees(np.arctan2(yy - cy, xx - cx)) + 180.0) % 360.0
        sector = upper & (rr >= 1.4 * r) & (rr < 1.6 * r)
        vals = []
        for k in range(12):
            m = sector & (ang >= k * 30.0) & (ang < (k + 1) * 30.0)
            if np.any(m):
                vals.append(float(box[m].mean()))
        vals = np.array(vals)
        cv = float(vals.std() / max(vals.mean(), 1e-6))

        # Corners of the component square must stay untouched.
        corners = np.concatenate([
            box[:4, :4].ravel(), box[:4, -4:].ravel(),
        ])
        corner_delta = float(np.abs(corners).max())

        on = led["id"] == "CORE_SIEGE"
        row = {
            "on_in_audit": on,
            "delta_at_0.8r": round(d_in, 2),
            "delta_at_1.5r": round(d_mid, 2),
            "delta_at_2.85r": round(d_edge, 2),
            "delta_at_3.0r": round(d_out, 2),
            "ring_cv_1.5r": round(cv, 3),
            "corner_delta": round(corner_delta, 2),
        }
        if on:
            row["pass"] = bool(d_in > 40.0 and d_edge < 1.6 and corner_delta < 6.0
                               and cv < 0.35 and d_out < 1.2)
        else:
            row["pass"] = bool(d_in < 0.5 and corner_delta < 1.0)
        ok = ok and row["pass"]
        rows[led["id"]] = row
    return {"rows": rows, "pass": ok}


# ---------------------------------------------------------------------------
# 3. default vs active state differences
# ---------------------------------------------------------------------------
def region_delta(diff: np.ndarray, box, thr=12.0) -> dict:
    x0, y0, x1, y1 = box
    reg = diff[y0:y1, x0:x1]
    return {"count": int((reg > thr).sum()), "max": round(float(reg.max()), 1)}


def gate_states() -> dict:
    d = load(DEFAULT)
    a = load(ACTIVE)
    diff = np.abs(d - a).mean(axis=2)

    order = control("CORE_ORDER")
    ox, oy = int(order["canvas"][0]), int(order["canvas"][1])
    siege = control("CORE_SIEGE")
    sx, sy = int(siege["canvas"][0]), int(siege["canvas"][1])

    rows = {
        "order_rotary": region_delta(diff, (ox - 45, oy - 45, ox + 45, oy + 45)),
        "siege_footswitch": region_delta(diff, (sx - 50, sy - 50, sx + 50, sy + 50)),
        "preset_star": region_delta(diff, (468, 6, 545, 42)),
        "ab_button": region_delta(diff, (238, 10, 282, 38)),
        "mix_lock": region_delta(diff, (730, 8, 758, 40)),
    }
    thresholds = {
        "order_rotary": 150, "siege_footswitch": 400, "preset_star": 4,
        "ab_button": 15, "mix_lock": 30,
    }
    for k, th in thresholds.items():
        rows[k]["threshold"] = th
        rows[k]["pass"] = bool(rows[k]["count"] >= th)
    return {"rows": rows, "pass": all(r["pass"] for r in rows.values())}


# ---------------------------------------------------------------------------
# 4. top bar darkness + live meters + contrast
# ---------------------------------------------------------------------------
def gate_top_bar() -> dict:
    d = load(DEFAULT)
    bar = d[0:48]
    bar_lum = lum(bar)

    mean_lum = float(bar_lum.mean())
    cream_frac = float((bar_lum > 225.0).mean())

    meter = next(e for e in LAYOUT["top_bar"]["elements"] if e["id"] == "meter")
    mx, my, mw, mh = (int(meter[k]) for k in ("x", "y", "w", "h"))
    mr = d[my:my + mh, mx:mx + mw]
    sat = mr.max(axis=2) - mr.min(axis=2)
    coloured = int((sat > 35.0).sum())

    # Rendered text should be bright parchment on the dark bar.
    text_pixels = bar_lum[bar_lum > 150.0]
    mid_pixels = bar_lum[bar_lum > 100.0]
    text_frac = float(mid_pixels.size) / float(bar_lum.size)

    rows = {
        "bar_mean_lum": round(mean_lum, 2),
        "cream_fraction": round(cream_frac, 4),
        "meter_coloured_px": coloured,
        "bright_text_px": int(text_pixels.size),
        "mid_text_px": int(mid_pixels.size),
        "bright_text_fraction": round(text_frac, 4),
        "text_to_bar_lum_ratio": round(float(mid_pixels.mean() / max(mean_lum, 1e-6)), 2),
    }
    ok = (mean_lum < 60.0 and cream_frac < 0.01 and coloured > 60
          and text_pixels.size > 400 and mid_pixels.size > 1000
          and text_frac < 0.16 and rows["text_to_bar_lum_ratio"] > 4.0)
    rows["pass"] = bool(ok)
    return {"rows": rows, "pass": ok}


# ---------------------------------------------------------------------------
# 5. About overlay
# ---------------------------------------------------------------------------
def gate_about() -> dict:
    d = load(DEFAULT)
    a = load(ABOUT)

    card = (480 - 130, 360 - 100, 480 + 130, 360 + 100)
    x0, y0, x1, y1 = card
    card_lum = lum(a[y0:y1, x0:x1])
    card_mean = float(card_lum.mean())
    card_text_px = int((card_lum > 100.0).sum())
    outside = np.concatenate([lum(a[0:60, 0:200]).ravel(),
                              lum(a[-60:, -200:]).ravel()])
    outside_mean = float(outside.mean())
    overall = float(lum(a).mean() / max(lum(d).mean(), 1e-6))
    gold_border = int(((a[y0:y1, x0:x1, 0] > 150) & (a[y0:y1, x0:x1, 1] > 110)
                       & (a[y0:y1, x0:x1, 2] < 120)).sum())

    rows = {
        "card_mean_lum": round(card_mean, 2),
        "card_bright_text_px": card_text_px,
        "gold_px": gold_border,
        "outside_mean_lum": round(outside_mean, 2),
        "overall_ratio_vs_default": round(overall, 3),
    }
    ok = card_text_px > 1200 and gold_border > 150 and overall < 0.55
    rows["pass"] = bool(ok)
    return {"rows": rows, "pass": ok}


# ---------------------------------------------------------------------------
# 6. layout scaling + knob drift
# ---------------------------------------------------------------------------
def white_knob_centroid(img: np.ndarray, cx: float, cy: float, d: float):
    """Circle centre from the medians of horizontal/vertical mask chords.

    Intensity centroids are biased by the specular highlight and the rotated
    shading; chord midpoints of a concentric disc stay stable to well under a
    pixel at every UI scale.
    """
    R = int(d * 0.62)
    x0, x1 = int(cx) - R, int(cx) + R
    y0, y1 = int(cy) - R, int(cy) + R
    reg = lum(img[y0:y1, x0:x1])
    sat = img[y0:y1, x0:x1].max(axis=2) - img[y0:y1, x0:x1].min(axis=2)
    mask = (reg > 95.0) & (sat < 60.0)

    xs_mid, ys_mid = [], []
    for row in range(mask.shape[0]):
        cols = np.nonzero(mask[row])[0]
        if cols.size >= 8:
            xs_mid.append((cols.min() + cols.max()) / 2.0)
    for col in range(mask.shape[1]):
        rows = np.nonzero(mask[:, col])[0]
        if rows.size >= 8:
            ys_mid.append((rows.min() + rows.max()) / 2.0)
    if not xs_mid or not ys_mid:
        return None
    return (x0 + float(np.median(xs_mid)), y0 + float(np.median(ys_mid)),
            int(mask.sum()))


def gate_scaling() -> dict:
    imgs = {1.0: load(DEFAULT), 0.85: load(S85), 1.5: load(S150)}
    rows = {}
    ok = True
    for scale, img in imgs.items():
        drifts = []
        for cid in ("CORE_WRATH", "CORE_DISCORD", "CORE_CLEAVE", "CORE_DECAY", "CORE_PURGE"):
            c = control(cid)
            ex, ey = c["canvas"][0] * scale, c["canvas"][1] * scale
            found = white_knob_centroid(img, ex, ey, c["visual_diameter_canvas"] * scale)
            if found is None:
                drifts.append(99.0)
                continue
            gx, gy, _ = found
            drifts.append(float(np.hypot(gx - ex, gy - ey)))
        key = f"{int(round(scale * 100))}%"
        rows[key] = {
            "max_knob_drift_px": round(max(drifts), 3),
            "mean_knob_drift_px": round(float(np.mean(drifts)), 3),
        }
        rows[key]["pass"] = bool(max(drifts) <= 1.5)
        ok = ok and rows[key]["pass"]
    return {"rows": rows, "pass": ok}


# ---------------------------------------------------------------------------
# 7. DSP regression smoke
# ---------------------------------------------------------------------------
def gate_dsp() -> dict:
    # Null test: bypass must be a digital zero.
    null = V.run_cli("4b_null", TESTS / "probe_delta.wav", {"CORE_ENGAGE": 0})
    null_ok = (null.get("returncode") == 0 and null.get("max_abs_diff") == 0.0
               and null.get("non_finite_samples") == 0)

    # Silence sweep.
    sil = V.run_cli("4b_silence", TESTS / "probe_silence_2s.wav",
                    {"CORE_ENGAGE": 1, "CORE_WRATH": 1, "CORE_ORDER": 4},
                    sweep="CORE_WRATH=0:1")
    sil_ok = (sil.get("returncode") == 0
              and sil.get("output_peak_dbfs", 0.0) < -120.0
              and sil.get("non_finite_samples") == 0)

    # 50/50 phase comb.
    phase = V3.gate_a_phase()

    # CPU RTF @ 96 kHz on a 4 s probe (amortises process start-up).
    import soundfile as sf
    sr = 96000
    tt = np.arange(int(4.0 * sr)) / float(sr)
    rtf_probe = TMP / "rtf_probe_96k.wav"
    sf.write(rtf_probe, 0.05 * np.sin(2.0 * np.pi * 440.0 * tt), sr, subtype="PCM_24")
    cpu = V.run_cli("4b_rtf", rtf_probe,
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
    a = Image.open(ACTIVE).convert("RGB")
    ab = Image.open(ABOUT).convert("RGB")

    def crop(img, cx, cy, half):
        return img.crop((int(cx - half), int(cy - half), int(cx + half), int(cy + half)))

    order = control("CORE_ORDER")
    siege = control("CORE_SIEGE")

    W = 1920
    margin = 14
    top_h = 540
    canvas_h = margin * 6 + top_h + 48 + 300 + 360 + 40
    collage = Image.new("RGB", (W, canvas_h), (24, 22, 19))
    draw = ImageDraw.Draw(collage)

    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except Exception:
        font = ImageFont.load_default()
        small = font

    def label(text, x, y, f=font):
        draw.text((x, y), text, fill=(232, 213, 170), font=f)

    y = margin
    label("4B default (preset 01, ENGAGE ON)", margin, y)
    label("4B active (SIEGE pressed, ORDER IV, B, *)", W // 2 + margin, y)
    y += 24

    panel_w = (W - 3 * margin) // 2
    panel_h = int(panel_w * 720 / 960)
    collage.paste(d.resize((panel_w, panel_h), Image.LANCZOS), (margin, y))
    collage.paste(a.resize((panel_w, panel_h), Image.LANCZOS), (W // 2 + margin // 2, y))
    y += panel_h + margin

    label("Top System Bar 1x", margin, y)
    y += 22
    collage.paste(d.crop((0, 0, 960, 48)), (margin, y))
    y += 48 + margin

    label("ORDER 3x (IV. FORGE = -120.29 deg)", margin, y)
    label("SIEGE footswitch + ruby LED 3x", margin + 640, y)
    label("About overlay", margin + 1280, y)
    y += 22

    occ = crop(d, order["canvas"][0], order["canvas"][1], 42).resize((300, 300), Image.LANCZOS)
    acc = crop(a, order["canvas"][0], order["canvas"][1], 42).resize((300, 300), Image.LANCZOS)
    collage.paste(occ, (margin, y))
    collage.paste(acc, (margin + 160, y))

    s1 = crop(d, siege["canvas"][0], siege["canvas"][1], 50).resize((300, 300), Image.LANCZOS)
    s2 = crop(a, siege["canvas"][0], siege["canvas"][1], 50).resize((300, 300), Image.LANCZOS)
    collage.paste(s1, (margin + 640, y))
    collage.paste(s2, (margin + 800, y))

    collage.paste(ab.crop((200, 140, 760, 580)).resize((560, 440), Image.LANCZOS),
                  (margin + 1280, y))

    collage.save(PLOTS / "visual_summary_collage.png")


# ---------------------------------------------------------------------------
def main() -> int:
    gates = {
        "snapshot_sizes": gate_sizes(),
        "led_halo": gate_leds(),
        "state_differences": gate_states(),
        "top_bar_dark_meters": gate_top_bar(),
        "about_overlay": gate_about(),
        "layout_scaling_drift": gate_scaling(),
        "dsp_regression": gate_dsp(),
    }

    build_collage()

    report = {
        "assets_mb": LAYOUT.get("assets_total_mb"),
        "gates": {k: bool(v["pass"]) for k, v in gates.items()},
        "details": gates,
        "overall_pass": all(v["pass"] for v in gates.values()),
    }
    (PLOTS / "ui_4b_metrics.json").write_text(json.dumps(report, indent=2))

    for k, v in gates.items():
        print(f"{k:24s} {'PASS' if v['pass'] else 'FAIL'}")
    print("overall", report["overall_pass"])
    return 0 if report["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
