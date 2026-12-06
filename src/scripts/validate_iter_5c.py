#!/usr/bin/env python3
"""Iteration 5C numeric validator (strictly no vision).

Gates
  1. Static font-floor audit across the Advanced drawer / scroll / top bar.
  2. Rendered stroke contrast, cap-height and clipping audit on 100 % PNGs.
  3. Discrete ORDER snap test (0 ms, exact plate angles, hard barriers).
  4. 5B / 4C / 3C regression smoke (drawer, spotlight, scrolls, presets, DSP).
  5. Assets budget and the customer-facing numeric collage.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
PLOTS = ROOT / "docs" / "reports" / "iter_5C_plots"
PLOTS_5B = ROOT / "docs" / "reports" / "iter_5B_plots"
TMP = ROOT / ".temp" / "iter_5C"
TESTS = ROOT / "data" / "test_inputs"
SNAP = ROOT / "build_linux" / "gk_ui_snapshot_artefacts" / "Release" / "gk_ui_snapshot"
CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
for p in (PLOTS, TMP):
    p.mkdir(parents=True, exist_ok=True)

TABS = ["input", "temporal", "mutator", "ampprep", "routing"]
ADV_LAYOUT = json.loads((ROOT / "assets" / "advanced_layout.json").read_text())


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float64)


def lum(img: np.ndarray) -> np.ndarray:
    return img.mean(axis=2)


def rel_lum(gray: np.ndarray) -> np.ndarray:
    c = np.clip(gray / 255.0, 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def text_stats(img: np.ndarray, box: tuple[int, int, int, int]) -> dict:
    """Ink stats inside (x0, y0, x1, y1). Text is light on dark."""
    x0, y0, x1, y1 = box
    g = lum(img)[y0:y1, x0:x1]
    if g.size == 0:
        return {"px": 0, "contrast": 0.0, "cap_h": 0, "clip_l": 0, "clip_r": 0}
    bg = float(np.median(g))
    mask = g > bg + 12.0
    n = int(mask.sum())
    if n < 12:
        return {"px": n, "contrast": 0.0, "cap_h": 0, "clip_l": 0, "clip_r": 0}
    ink = float(np.percentile(g[mask], 95.0))
    contrast = float((rel_lum(np.array(ink)) + 0.05) / (rel_lum(np.array(bg)) + 0.05))
    ys, xs = np.nonzero(mask)
    return {
        "px": n,
        "contrast": round(contrast, 2),
        "cap_h": int(ys.max() - ys.min() + 1),
        "clip_l": int(xs.min()),
        "clip_r": int(g.shape[1] - 1 - xs.max()),
        "bbox_x": [int(xs.min()), int(xs.max())],
    }


# ---------------------------------------------------------------------------
# 1. Static font floor
# ---------------------------------------------------------------------------
FONT_FILES = [
    "src/ui/advanced_drawer.cpp",
    "src/ui/adv_controls.cpp",
    "src/ui/alchemical_scroll.cpp",
    "src/ui/top_system_bar.cpp",
    "src/ui/calibrated_knob.cpp",
]
FONT_RE = re.compile(
    r"(?:displayFont|uiFont|uiBoldFont|bodyFont|boldFont)\s*\(\s*"
    r"(?:juce::jmax\s*\(\s*)?([0-9]+(?:\.[0-9]+)?)f"
)


def gate_font_floor() -> dict:
    rows = []
    minimum = 99.0
    floor = float(ADV_LAYOUT.get("typography", {}).get("floor_px", 10.0))
    for rel in FONT_FILES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for m in FONT_RE.finditer(text):
            size = float(m.group(1))
            minimum = min(minimum, size)
            if size < floor:
                line = text[:m.start()].count("\n") + 1
                rows.append({"file": rel, "line": line, "size": size})
    contract = {
        "header_title_17": "displayFont (17.0f)" in (ROOT / FONT_FILES[0]).read_text(),
        "header_subtitle_12": "uiFont (12.0f)" in (ROOT / FONT_FILES[0]).read_text(),
        "tab_name_12_8": "uiBoldFont (12.8f)" in (ROOT / FONT_FILES[0]).read_text(),
        "group_title_11": "uiBoldFont (11.0f)" in (ROOT / FONT_FILES[0]).read_text(),
        "card_label_11_5": "boldFont (juce::jmax (11.5f" in (ROOT / FONT_FILES[1]).read_text(),
        "card_value_12_2": "uiBoldFont (juce::jmax (12.0f, 12.2f" in (ROOT / FONT_FILES[1]).read_text(),
        "scroll_title_12_8": "displayFont (12.8f)" in (ROOT / FONT_FILES[2]).read_text(),
        "top_preset_13_4": "bodyFont (juce::jmax (13.4f" in (ROOT / FONT_FILES[3]).read_text(),
        "top_advanced_12_2": "boldFont (12.2f)" in (ROOT / FONT_FILES[3]).read_text(),
        "json_floor_10": floor >= 10.0,
    }
    ok = not rows and minimum >= floor and all(contract.values())
    return {"minimum_px": minimum, "floor_px": floor, "violations": rows,
            "contract": contract, "pass": bool(ok)}


# ---------------------------------------------------------------------------
# 2. Rendered legibility
# ---------------------------------------------------------------------------
def card_text_boxes(c: dict) -> list[tuple[str, tuple[int, int, int, int], bool]]:
    x, y, w, h = (int(c[k]) for k in ("x", "y", "w", "h"))
    boxes = [("label", (x + 4, y + h - 44, x + w - 4, y + h - 31), True)]
    typ = c.get("type")
    if c.get("id") in ("ADV_MIDI_NOTE_MIN", "ADV_MIDI_NOTE_MAX"):
        boxes.append(("value", (x + 16, y + 16, x + w - 16, y + 42), True))
    elif typ in ("knob", "toggle"):
        boxes.append(("value", (x + 4, y + h - 31, x + w - 4, y + h - 18), True))
    elif typ == "dropdown":
        boxes.append(("value", (x + 14, y + 15, x + w - 14, y + 38), True))
    elif typ == "segmented":
        boxes.append(("value", (x + 12, y + 14, x + w - 12, y + 40), True))
    elif typ == "stepper":
        boxes.append(("value", (x + 16, y + 16, x + w - 16, y + 42), True))
    return boxes


def rendered_rois() -> list[dict]:
    rois: list[dict] = []

    def add(tab_key, kind, name, box, cap=True, clip=False, card=None, dim=False):
        rois.append({"tab": tab_key, "kind": kind, "name": name, "box": box,
                     "cap": cap, "clip": clip, "card": card, "dim": dim})

    # Top bar (present in every tab image; audit from tab II).
    add("temporal", "topbar", "preset", (330, 14, 468, 34), cap=True)
    add("temporal", "topbar", "advanced", (580, 14, 650, 34), cap=True)
    add("temporal", "topbar", "slot_a", (239, 14, 253, 34), cap=True)
    add("temporal", "topbar", "slot_b", (269, 14, 281, 34), cap=True)
    add("temporal", "topbar", "mix_label", (672, 15, 698, 33), cap=False)
    add("temporal", "topbar", "out_label", (766, 15, 792, 33), cap=False)
    add("temporal", "topbar", "meter_in", (833, 14, 851, 23), cap=False)
    add("temporal", "topbar", "meter_out", (833, 25, 851, 34), cap=False)
    add("temporal", "topbar", "undo_icon", (178, 12, 202, 36), cap=False)

    # Drawer header (tab II).
    add("temporal", "header", "title", (20, 5, 145, 31), cap=True)
    add("temporal", "header", "subtitle", (200, 5, 760, 31), cap=True)

    # Left tab column on every tab.
    for i, t in enumerate(TABS):
        y0 = 386 + int(round(i * 63.5)) + 12
        add(t, "tab", f"tab{i}_number", (30, y0, 52, y0 + 34), cap=True)
        add(t, "tab", f"tab{i}_name", (54, y0, 166, y0 + 34), cap=True)

    # Groups, control cards and info cards per tab from the JSON contract.
    for ti, tab in enumerate(ADV_LAYOUT["tabs"]):
        key = TABS[ti]
        for grp in tab["groups"]:
            x, y = int(grp["x"]), int(grp["y"])
            add(key, "group", grp["id"], (x, y - 2, x + min(int(grp["w"]), 220), y + 12),
                cap=True)
        for c in tab["controls"]:
            if c.get("type") == "info":
                x, y, w, h = (int(c[k]) for k in ("x", "y", "w", "h"))
                add(key, "info", c["id"] + "_title", (x + 10, y + 5, x + w - 10, y + 21),
                    cap=True)
                add(key, "info", c["id"] + "_body", (x + 10, y + 24, x + w - 10, y + h - 6),
                    cap=True)
                continue
            for kind, box, cap in card_text_boxes(c):
                add(key, kind, c["id"] + "_" + kind, box, cap=cap,
                    clip=True, card=(int(c["x"]), int(c["y"]),
                                     int(c["w"]), int(c["h"])))

    # Scroll header (all five scrolls).
    for t in TABS:
        add(t, "scroll", "title", (664, 393, 930, 410), cap=True)
        add(t, "scroll", "caption", (664, 410, 930, 425), cap=True)

    # Dimmed / linked AMP-PREP knobs (PURGE LINK active) -> relaxed contrast.
    for cid in ("ADV_HPF_MANUAL", "ADV_LPF_MANUAL", "ADV_MID_GAIN"):
        c = next(x for x in ADV_LAYOUT["tabs"][3]["controls"] if x["id"] == cid)
        for kind, box, cap in card_text_boxes(c):
            add("ampprep", "dim", cid + "_" + kind, box, cap=False, dim=True)
    return rois


def gate_legibility() -> dict:
    images = {t: load(PLOTS / f"ui_5c_tab{i + 1}_{t}_100.png") for i, t in enumerate(TABS)}
    rows = []
    ok = True
    for r in rendered_rois():
        st = text_stats(images[r["tab"]], r["box"])
        need = 3.2 if r["dim"] else 5.5
        checks = [st["px"] >= 20, st["contrast"] >= need]
        if r["cap"]:
            checks.append(st["cap_h"] >= 8)
        if r["clip"] and r["card"] is not None:
            cx, cy, cw, ch = r["card"]
            lx = r["box"][0] - cx + st.get("bbox_x", [0, 0])[0]
            rx = cx + cw - 1 - (r["box"][0] + st.get("bbox_x", [0, 0])[1])
            checks.append(lx >= 2 and rx >= 2)
            st["card_margin_l"] = lx
            st["card_margin_r"] = rx
        passed = all(checks)
        ok = ok and passed
        rows.append({"tab": r["tab"], "kind": r["kind"], "name": r["name"],
                     "contrast": st["contrast"], "cap_h": st["cap_h"],
                     "px": st["px"], "need": need, "pass": bool(passed)})
    worst = min((x for x in rows if not x.get("dim")), key=lambda x: x["contrast"])
    cap_floor = min(x["cap_h"] for x in rows if x["cap_h"] > 0 and x["kind"] != "topbar")
    return {"rows": rows, "roi_count": len(rows),
            "min_contrast_active": worst["contrast"],
            "min_contrast_roi": worst["name"],
            "min_cap_height": cap_floor,
            "failures": [x for x in rows if not x["pass"]],
            "pass": bool(ok)}


# ---------------------------------------------------------------------------
# 3. Discrete ORDER
# ---------------------------------------------------------------------------
def gate_order() -> dict:
    proc = subprocess.run([str(SNAP), str(TMP), "--order-snap-test"],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    out = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    m = re.search(r"max_err_deg=([0-9.]+)", out)
    err = float(m.group(1)) if m else 999.0
    src = (ROOT / "src/ui/order_rotary_switch.cpp").read_text()
    hdr = (ROOT / "src/ui/order_rotary_switch.h").read_text()
    no_anim = ("smoothstep" not in src and "startTimer" not in src
               and "timerCallback" not in src and "animStart" not in src
               and "juce::Timer" not in hdr)
    ok = (proc.returncode == 0 and err < 1.6 and "barriers=true" in out
          and "pass=true" in out and no_anim)
    return {"output": out, "max_err_deg": err, "no_animation_source": bool(no_anim),
            "pass": bool(ok)}


# ---------------------------------------------------------------------------
# 4. Regressions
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


def patch_delta(a: np.ndarray, b: np.ndarray, x: int, y: int, r: int = 4) -> float:
    return float(np.abs(lum(a)[y - r:y + r + 1, x - r:x + r + 1]
                        - lum(b)[y - r:y + r + 1, x - r:x + r + 1]).mean())


def gate_drawer() -> dict:
    closed = load(PLOTS / "ui_5c_closed_100.png")
    tab1 = load(PLOTS / "ui_5c_tab1_input_100.png")
    d = np.abs(lum(tab1) - lum(closed))
    top_outside = np.concatenate([d[0:48, :570].ravel(), d[0:48, 660:].ravel()])
    adv_closed = closed[10:38, 576:654].mean(axis=(0, 1))
    adv_open = tab1[10:38, 576:654].mean(axis=(0, 1))
    adv_lit = float(adv_open.mean() - adv_closed.mean())
    clearance = ADV_LAYOUT["drawer"]["y"] - ADV_LAYOUT["measurements"]["baked_label_bottom_y"]
    ok = float(np.abs(top_outside).max()) == 0.0 and adv_lit >= 8.0 and clearance >= 10
    return {"top_bar_max_diff": round(float(np.abs(top_outside).max()), 2),
            "advanced_button_delta": round(adv_lit, 2),
            "advanced_button_rgb": [round(float(v), 1) for v in adv_open],
            "label_clearance_px": clearance, "pass": bool(ok)}


def gate_spotlight() -> dict:
    closed = load(PLOTS / "ui_5c_closed_100.png")
    centers = {"CORE_WRATH": (302, 273), "CORE_DISCORD": (391, 273),
               "CORE_CLEAVE": (480, 273), "CORE_DECAY": (570, 273),
               "CORE_PURGE": (659, 273)}
    related = {1: ["CORE_CLEAVE", "CORE_DECAY"],
               2: ["CORE_WRATH", "CORE_DISCORD", "CORE_DECAY"],
               3: ["CORE_PURGE"]}
    per_tab = {}
    ok = True
    for idx, ids in related.items():
        img = load(PLOTS / f"ui_5c_tab{idx + 1}_{TABS[idx]}_100.png")
        deltas = {k: round(patch_delta(img, closed, x, y), 2)
                  for k, (x, y) in centers.items()}
        veil_old = lum(closed)[292:308, 692:708].mean()
        veil_new = lum(img)[292:308, 692:708].mean()
        ratio = float(veil_new / max(1e-6, veil_old))
        rel_max = max(deltas[k] for k in ids)
        tab_ok = rel_max <= 2.0 and 0.50 <= ratio <= 0.85
        per_tab[str(idx)] = {"related": ids, "hole_delta": deltas,
                             "veil_ratio": round(ratio, 3), "pass": tab_ok}
        ok = ok and tab_ok
    return {"per_tab": per_tab, "pass": bool(ok)}


def gate_brackets() -> dict:
    rows = {}
    ok = True
    for i, tab in enumerate(TABS, 1):
        s = lum(load(PLOTS / f"ui_5c_tab{i}_{tab}_100.png"))[386:700, 634:938]
        band = s[5:34] > 70
        cols = band.sum(0)
        xs = np.where(cols > 0)[0]
        runs = []
        if len(xs):
            st = pr = int(xs[0])
            for x in xs[1:]:
                x = int(x)
                if x - pr > 1:
                    runs.append((st, pr))
                    st = x
                pr = x
            runs.append((st, pr))
        brackets = [r for r in runs if r[1] < 24 or r[0] > 280]
        texts = [r for r in runs if 24 <= r[0] <= 280]
        left_gap = (min(r[0] for r in texts)
                    - max(r[1] for r in brackets if r[1] < 24)) \
            if texts and any(r[1] < 24 for r in brackets) else 0
        right_gap = (min(r[0] for r in brackets if r[0] > 280)
                     - max(r[1] for r in texts)) \
            if texts and any(r[0] > 280 for r in brackets) else 0
        tab_ok = left_gap >= 10 and right_gap >= 10
        rows[tab] = {"left_gap_px": int(left_gap), "right_gap_px": int(right_gap),
                     "clusters": runs[:10], "pass": tab_ok}
        ok = ok and tab_ok
    return {"tabs": rows, "pass": bool(ok)}


def compare_mats(mats: list[np.ndarray]) -> dict:
    pairs = []
    for i in range(len(mats)):
        for j in range(i + 1, len(mats)):
            a, b = mats[i], mats[j]
            mad = float(np.abs(a - b).mean())
            corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
            ia, ib = a > 50, b > 50
            union = int((ia | ib).sum())
            iou = int((ia & ib).sum()) / union if union else 1.0
            pairs.append({"a": i, "b": j, "mean_abs_diff": round(mad, 2),
                          "corr": round(corr, 3), "ink_iou": round(iou, 3)})
    return {"pairs": pairs,
            "min_diff": min(p["mean_abs_diff"] for p in pairs),
            "max_corr": max(p["corr"] for p in pairs),
            "max_iou": max(p["ink_iou"] for p in pairs)}


def gate_distinct() -> dict:
    mats = []
    for i, tab in enumerate(TABS, 1):
        s = lum(load(PLOTS / f"ui_5c_tab{i}_{tab}_100.png"))[426:686, 644:928]
        mats.append(np.asarray(Image.fromarray(s.astype(np.uint8))
                               .resize((96, 96), Image.LANCZOS), dtype=float))
    d = compare_mats(mats)
    ok = d["min_diff"] >= 4.0 and d["max_corr"] <= 0.80 and d["max_iou"] <= 0.35
    return {"tabs": d, "pass": bool(ok)}


def gate_scale() -> dict:
    im = Image.open(PLOTS / "ui_5c_tab2_scale_150.png")
    arr = np.asarray(im.convert("L"))
    return {"size": list(im.size), "std": round(float(arr.std()), 2),
            "pass": im.size == (1440, 1080) and float(arr.std()) > 5.0}


def gate_cc(cc_text: str) -> dict:
    ok = "pass=true" in cc_text and "learned=true" in cc_text \
        and "survived_preset=true" in cc_text
    return {"output": cc_text.strip().splitlines()[-1] if cc_text.strip() else "",
            "pass": bool(ok)}


def gate_presets(presets: dict) -> dict:
    ok = presets.get("preset_count") == 14 and bool(presets.get("auto_unlink")) \
        and bool(presets.get("pass"))
    return {"count": presets.get("preset_count"),
            "auto_unlink": bool(presets.get("auto_unlink")), "pass": bool(ok)}


def run_cli(tag: str, input_path: Path, params: dict, **kw) -> dict:
    out = TMP / f"{tag}.wav"
    metrics = TMP / f"{tag}.json"
    cmd = [str(CLI), "--in", str(input_path.relative_to(ROOT)),
           "--out", str(out), "--json-metrics", str(metrics)]
    for k, v in params.items():
        cmd += ["--param", f"{k}={v}"]
    if "sweep" in kw:
        cmd += ["--sweep", kw["sweep"]]
    if "sr" in kw:
        cmd += ["--sr", str(kw["sr"])]
    if "tail" in kw:
        cmd += ["--tail", str(kw["tail"])]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0 or not metrics.exists():
        return {"returncode": proc.returncode, "error": proc.stderr[-400:]}
    data = json.loads(metrics.read_text())
    data["returncode"] = proc.returncode
    return data


def gate_preset_audio(presets: dict) -> dict:
    rows = []
    ok = True
    di = TESTS / "di_chug_dropE.wav"
    for idx, preset in enumerate(presets.get("presets", [])):
        res = run_cli(f"preset_{idx:02d}", di, preset.get("values", {}), tail=0.15)
        peak = float(res.get("output_peak_dbfs", -200.0))
        rms = float(res.get("output_rms_dbfs", -200.0))
        nonfinite = int(res.get("non_finite_samples", 1))
        row_ok = (res.get("returncode") == 0 and nonfinite == 0
                  and peak <= -1.5 and rms > -70.0)
        rows.append({"index": idx, "name": preset.get("name"),
                     "peak_dbfs": round(peak, 2), "rms_dbfs": round(rms, 2),
                     "non_finite": nonfinite, "pass": row_ok})
        ok = ok and row_ok
    return {"rows": rows, "max_peak_dbfs": max(r["peak_dbfs"] for r in rows),
            "min_rms_dbfs": min(r["rms_dbfs"] for r in rows), "pass": bool(ok)}


def gate_dsp() -> dict:
    null = run_cli("null", TESTS / "probe_delta.wav", {"CORE_ENGAGE": 0})
    null_ok = (null.get("returncode") == 0 and null.get("max_abs_diff") == 0.0
               and null.get("non_finite_samples") == 0)

    sil = run_cli("silence", TESTS / "probe_silence_2s.wav",
                  {"CORE_ENGAGE": 1, "CORE_WRATH": 1.0, "CORE_ORDER": 4},
                  sweep="CORE_WRATH=0:1")
    sil_ok = (sil.get("returncode") == 0
              and sil.get("output_peak_dbfs", 0.0) < -120.0
              and sil.get("non_finite_samples") == 0)

    import soundfile as sf
    sr48 = 48000
    freqs = [1000.0, 5000.0, 10000.0, 12000.0, 14000.0]
    base = {"CORE_WRATH": 0.0, "CORE_PURGE": 0.0, "CORE_ENGAGE": 1.0,
            "ADV_PICK_BLEND": 0.0, "ADV_COMB_FEEDBACK": 0.0, "SYS_MIX": 50.0,
            "ADV_PURGE_LINK": 1.0}
    ripples = []
    for drive in (0.0, 50.0):
        gains = []
        for f in freqs:
            probe = TMP / f"phase_{int(f)}_{int(drive)}.wav"
            tt = np.arange(int(1.5 * sr48)) / float(sr48)
            sf.write (probe, 0.01 * np.sin(2.0 * np.pi * f * tt), sr48, subtype="PCM_24")
            res = run_cli(f"phase_{int(f)}_{int(drive)}", probe,
                          dict(base, ADV_PRE_SAT_DRIVE=drive), sr=sr48)
            if res.get("returncode") != 0:
                gains.append(-200.0)
                continue
            y, _ = sf.read(TMP / f"phase_{int(f)}_{int(drive)}.wav", always_2d=True)
            seg = y.mean(axis=1)[int(0.6 * sr48):]
            amp = float(np.sqrt(2.0) * np.sqrt(np.mean(seg ** 2) + 1e-24))
            gains.append(20.0 * np.log10(max(amp, 1e-12) / 0.01))
        arr = np.array(gains)
        ripples.append(float(np.max(np.abs(arr - arr.mean()))))
    ripple = max(ripples)
    phase_ok = ripple < 0.5

    sr = 96000
    t = np.arange(int(3.0 * sr)) / float(sr)
    rtf_probe = TMP / "rtf_probe.wav"
    sf.write(rtf_probe, 0.05 * np.sin(2.0 * np.pi * 440.0 * t), sr, subtype="PCM_24")
    cpu = run_cli("rtf", rtf_probe, {"CORE_ENGAGE": 1, "CORE_ORDER": 4,
                                    "CORE_WRATH": 0.8}, sr=sr, tail=0.1)
    rtf = float(cpu.get("rtf", 999.0))
    cpu_ok = cpu.get("returncode") == 0 and rtf < 0.025

    rows = {
        "null": {"max_abs_diff": null.get("max_abs_diff"), "pass": bool(null_ok)},
        "silence_sweep": {"peak_dbfs": sil.get("output_peak_dbfs"), "pass": bool(sil_ok)},
        "phase_comb": {"ripple_db": round(ripple, 4), "pass": bool(phase_ok)},
        "cpu_rtf_96k": {"rtf": round(rtf, 5), "pass": bool(cpu_ok)},
    }
    return {"rows": rows, "pass": all(r["pass"] for r in rows.values())}


def gate_undo() -> dict:
    proc = subprocess.run([str(SNAP), str(TMP), "--undo-test"],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    line = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    ok = proc.returncode == 0 and "pass=true" in line
    return {"output": line, "pass": bool(ok)}


def gate_assets() -> dict:
    files = [p for p in (ROOT / "assets").rglob("*") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    rasters = [p for p in files if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp")]
    raster_bytes = sum(p.stat().st_size for p in rasters)
    return {"bytes": total, "mb": round(total / 1024 / 1024, 3),
            "raster_count": len(rasters), "raster_bytes": raster_bytes,
            "raster_unchanged": len(rasters) == 14 and raster_bytes == 3214713,
            "pass": total <= int(3.5 * 1024 * 1024) and len(rasters) == 14
                    and raster_bytes == 3214713}


# ---------------------------------------------------------------------------
# 5. Collage (before 5B vs after 5C)
# ---------------------------------------------------------------------------
def crop2x(path: Path, box: tuple[int, int, int, int]) -> Image.Image:
    im = Image.open(path).convert("RGB").crop(box)
    return im.resize((im.width * 2, im.height * 2), Image.LANCZOS)


def build_collage() -> None:
    W = 1920
    canvas = Image.new("RGB", (W, 1980), (16, 14, 11))
    d = ImageDraw.Draw(canvas)
    sans = ImageFont.truetype(str(ROOT / "assets" / "UISans-Regular.ttf"), 13)
    bold = ImageFont.truetype(str(ROOT / "assets" / "UISans-Bold.ttf"), 15)
    title = ImageFont.truetype(str(ROOT / "assets" / "EBGaramond12-Bold.ttf"), 25)

    d.text((18, 12), "ITERATION 5C  ·  LEGIBILITY + DISCRETE ORDER", font=title,
           fill=(232, 213, 170))

    tw, th = 372, 279
    for i, tab in enumerate(TABS):
        im = Image.open(PLOTS / f"ui_5c_tab{i + 1}_{tab}_100.png").convert("RGB")
        x = 18 + i * (tw + 6)
        y = 54
        canvas.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        d.rectangle([x, y, x + tw, y + th], outline=(74, 60, 38), width=1)
        d.text((x + 5, y + 3), tab.upper(), font=bold, fill=(240, 199, 110))

    # Full Tab II and Tab IV at 100 %.
    fy = 350
    for j, tab in enumerate(("temporal", "ampprep")):
        im = Image.open(PLOTS / f"ui_5c_tab{2 + 2 * j}_{tab}_100.png").convert("RGB")
        x = 18 + j * 966
        canvas.paste(im.resize((940, 705), Image.LANCZOS), (x, fy))
        d.rectangle([x, fy, x + 940, fy + 705], outline=(74, 60, 38), width=1)
        d.text((x + 6, fy + 4), f"TAB {['II. TEMPORAL', 'IV. AMP-PREP'][j]} · 100 %",
               font=bold, fill=(240, 199, 110))

    # Before / after 2x crops.
    pairs = [
        ("KNOB CARD  XFADE", (184, 514, 288, 602)),
        ("INFO CARD  FB CAP", (514, 610, 618, 700)),
        ("SCROLL HEADER", (634, 386, 938, 432)),
    ]
    y = 1085
    for label, box in pairs:
        d.text((18, y), label + "  ·  5B (before)  |  5C (after)", font=bold,
               fill=(232, 213, 170))
        y += 22
        before = crop2x(PLOTS_5B / "ui_5b_tab2_temporal_100.png", box)
        after = crop2x(PLOTS / "ui_5c_tab2_temporal_100.png", box)
        canvas.paste(before, (18, y))
        canvas.paste(after, (18 + before.width + 12, y))
        y += max(before.height, after.height) + 14

    # Top bar before / after at 2x.
    d.text((18, y), "TOP SYSTEM BAR  ·  5B (before)  |  5C (after)", font=bold,
           fill=(232, 213, 170))
    y += 22
    before = crop2x(PLOTS_5B / "ui_5b_closed_100.png", (0, 0, 960, 48))
    after = crop2x(PLOTS / "ui_5c_closed_100.png", (0, 0, 960, 48))
    canvas.paste(before, (18, y))
    canvas.paste(after, (18, y + before.height + 8))
    y += before.height * 2 + 16

    d.text((18, y), "14 factory presets · peak <= -1.5 dBFS · ORDER 0 ms · "
                    "0 new raster bytes · 100 % vector", font=sans, fill=(196, 180, 152))
    canvas.save(PLOTS / "visual_summary_collage.png")

    # Dedicated 2x top bar artefact.
    Image.open(PLOTS / "ui_5c_closed_100.png").convert("RGB") \
        .crop((0, 0, 960, 48)).resize((1920, 96), Image.LANCZOS) \
        .save(PLOTS / "top_bar_2x.png")


# ---------------------------------------------------------------------------
def main() -> int:
    subprocess.run([str(SNAP), str(PLOTS), "--iter-5c"], cwd=ROOT,
                   capture_output=True, text=True, timeout=900)
    subprocess.run([str(SNAP), str(PLOTS), "--presets-audit"], cwd=ROOT,
                   capture_output=True, text=True, timeout=600)
    cc = subprocess.run([str(SNAP), str(PLOTS), "--cc-learn-test"], cwd=ROOT,
                        capture_output=True, text=True, timeout=600)
    presets = json.loads((PLOTS / "presets_5c.json").read_text())

    metrics = {
        "iteration": "5C",
        "font_floor_audit": gate_font_floor(),
        "legibility_audit": gate_legibility(),
        "order_discrete_snap": gate_order(),
        "utf8_source_audit": gate_utf8(),
        "drawer_clearance": gate_drawer(),
        "spotlight_check": gate_spotlight(),
        "scroll_bracket_clearance": gate_brackets(),
        "scroll_5_distinctness": gate_distinct(),
        "scale_150_check": gate_scale(),
        "cc_learn": gate_cc(cc.stdout),
        "undo_transactions": gate_undo(),
        "presets_audit": gate_presets(presets),
        "preset_audio_sanity": gate_preset_audio(presets),
        "dsp_regression": gate_dsp(),
        "assets_budget": gate_assets(),
    }
    metrics["overall"] = all(v["pass"] for k, v in metrics.items()
                             if k not in ("iteration", "overall"))
    (PLOTS / "ui_5c_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    build_collage()

    for k, v in metrics.items():
        if k in ("iteration", "overall"):
            continue
        print(f"{k:30s} {'PASS' if v['pass'] else 'FAIL'}")
    print("overall", metrics["overall"])
    return 0 if metrics["overall"] else 6


if __name__ == "__main__":
    raise SystemExit(main())
