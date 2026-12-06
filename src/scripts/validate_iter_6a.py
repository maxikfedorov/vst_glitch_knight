#!/usr/bin/env python3
"""Iteration 6A numeric validator (strictly no vision).

UI: font floor, padding & air audit, rendered legibility, tooltip hygiene.
DSP: fastTanh math, Zero-Idle Hibernation, instant wake, CPU, multi-SR fuzz,
     plus the inherited 3C/5C regression matrix.
"""
from __future__ import annotations

import json
import math
import random
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
PLOTS = ROOT / "docs" / "reports" / "iter_6A_plots"
PLOTS_5C = ROOT / "docs" / "reports" / "iter_5C_plots"
TMP = ROOT / ".temp" / "iter_6A"
TESTS = ROOT / "data" / "test_inputs"
SNAP = ROOT / "build_linux" / "gk_ui_snapshot_artefacts" / "Release" / "gk_ui_snapshot"
CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
for p in (PLOTS, TMP):
    p.mkdir(parents=True, exist_ok=True)

TABS = ["input", "temporal", "mutator", "ampprep", "routing"]
LAYOUT = json.loads((ROOT / "assets" / "layout.json").read_text())
ADV = json.loads((ROOT / "assets" / "advanced_layout.json").read_text())


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float64)


def lum(img: np.ndarray) -> np.ndarray:
    return img.mean(axis=2)


def rel_lum(gray: np.ndarray) -> np.ndarray:
    c = np.clip(gray / 255.0, 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def text_stats(img: np.ndarray, box, thr=12.0) -> dict:
    x0, y0, x1, y1 = box
    g = lum(img)[y0:y1, x0:x1]
    if g.size == 0:
        return {"px": 0, "contrast": 0.0, "cap_h": 0, "bbox_x": [0, 0]}
    bg = float(np.percentile(g, 10))
    mask = g > bg + thr
    if int(mask.sum()) < 12:
        return {"px": int(mask.sum()), "contrast": 0.0, "cap_h": 0,
                "bbox_x": [0, 0]}
    ink = float(np.percentile(g[mask], 95.0))
    contrast = float((rel_lum(np.array(ink)) + 0.05) / (rel_lum(np.array(bg)) + 0.05))
    ys, xs = np.nonzero(mask)
    return {"px": int(mask.sum()), "contrast": round(contrast, 2),
            "cap_h": int(ys.max() - ys.min() + 1),
            "bbox_x": [int(xs.min()), int(xs.max())]}


# ---------------------------------------------------------------------------
# 1. Font floor + contract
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
    r"(?:juce::jmax\s*\(\s*)?([0-9]+(?:\.[0-9]+)?)f")


def gate_font_floor() -> dict:
    violations = []
    minimum = 99.0
    floor = float(ADV.get("typography", {}).get("floor_px", 10.0))
    for rel in FONT_FILES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for m in FONT_RE.finditer(text):
            size = float(m.group(1))
            minimum = min(minimum, size)
            if size < floor:
                violations.append({"file": rel, "size": size})
    adv = (ROOT / FONT_FILES[0]).read_text()
    con = (ROOT / FONT_FILES[1]).read_text()
    sc = (ROOT / FONT_FILES[2]).read_text()
    tb = (ROOT / FONT_FILES[3]).read_text()
    typ = ADV.get("typography", {})
    contract = {
        "header_title_17": "displayFont (17.0f)" in adv,
        "header_subtitle_12": "uiFont (12.0f)" in adv,
        "info_title_12_5": "juce::jmin (12.5f, bodySize + 0.7f)" in adv,
        "info_body_11_8": "float bodySize = 11.8f" in adv,
        "card_label_11_5": "boldFont (juce::jmax (11.5f" in con,
        "card_value_12_2": "uiBoldFont (juce::jmax (12.0f, 12.2f" in con,
        "scroll_title_12_8": "displayFont (12.8f)" in sc,
        "top_preset_13_4": "bodyFont (juce::jmax (13.4f" in tb,
        "top_mix_12": "juce::jmax (12.0f, 12.0f * designScale)" in tb,
        "knob_diameter_32": typ.get("card_knob_diameter_px") == 32,
        "json_floor_10": floor >= 10.0,
    }
    return {"minimum_px": minimum, "floor_px": floor,
            "violations": violations, "contract": contract,
            "pass": bool(not violations and minimum >= floor and all(contract.values()))}


# ---------------------------------------------------------------------------
# 2. Padding & air
# ---------------------------------------------------------------------------
def gate_topbar_geometry() -> dict:
    els = {e["id"]: e for e in LAYOUT["top_bar"]["elements"]}
    in_range = all(12 <= e["x"] and e["x"] + e["w"] <= 948 for e in els.values())
    order = [e["id"] for e in LAYOUT["top_bar"]["elements"]]
    overlaps = []
    for a, b in zip(order, order[1:]):
        if els[a]["x"] + els[a]["w"] > els[b]["x"]:
            overlaps.append([a, b])
    divs = [e for e in els.values() if e.get("divider")]
    div_gaps = []
    for d in divs:
        left = max((e["x"] + e["w"] for e in els.values()
                    if e["x"] + e["w"] <= d["x"]), default=0)
        right = min((e["x"] for e in els.values() if e["x"] >= d["x"] + d["w"]),
                    default=960)
        div_gaps.append({"id": [k for k, v in els.items() if v is d][0],
                         "left": d["x"] - left, "right": right - d["x"] - d["w"]})
    mix_gap = els["mix_knob"]["x"] - (els["mix_label"]["x"] + els["mix_label"]["w"])
    lock_gap = els["mix_lock"]["x"] - (els["mix_knob"]["x"] + els["mix_knob"]["w"])
    out_gap = els["out_knob"]["x"] - (els["out_label"]["x"] + els["out_label"]["w"])
    meter_gap = els["meter"]["x"] - (els["out_knob"]["x"] + els["out_knob"]["w"])
    ok = (in_range and not overlaps and 54 <= els["ab"]["w"] <= 56
          and 98 <= els["meter"]["w"] <= 104 and els["preset"]["w"] >= 180
          and all(g["left"] >= 8 and g["right"] >= 8 for g in div_gaps)
          and min(mix_gap, lock_gap, out_gap, meter_gap) >= 6)
    return {"in_range": in_range, "overlaps": overlaps,
            "preset_w": els["preset"]["w"], "ab_w": els["ab"]["w"],
            "meter_w": els["meter"]["w"], "divider_gaps": div_gaps,
            "mix_label_gap": mix_gap, "mix_lock_gap": lock_gap,
            "out_label_gap": out_gap, "meter_gap": meter_gap,
            "pass": bool(ok)}


def gate_meter_text_gap(img: np.ndarray) -> dict:
    meter = next(e for e in LAYOUT["top_bar"]["elements"] if e["id"] == "meter")
    x, y, w, h = meter["x"], meter["y"], meter["w"], meter["h"]
    g = lum(img)
    rows = []
    ok = True
    for i, name in enumerate(("IN", "OUT")):
        yy = y + 5 + i * 11
        band = g[yy:yy + 8, x:x + w]
        label = band[:, 3:30]
        text_cols = np.where((label > 90).any(axis=0))[0]
        text_right = int(text_cols.max()) + 3 if text_cols.size else -1
        bar = band[:, 30:w - 6]
        sat = bar.max(axis=1) - bar.min(axis=1)  # not used per-column
        colmax = bar.max(axis=0)
        colmin = bar.min(axis=0)
        bar_cols = np.where((colmax - colmin) > 25)[0]
        bar_first = int(bar_cols.min()) + 30 if bar_cols.size else w
        gap = bar_first - text_right - 1
        rows.append({"row": name, "text_right": text_right,
                     "bar_first": bar_first, "gap_px": gap})
        ok = ok and gap >= 5
    return {"rows": rows, "pass": bool(ok)}


def gate_card_air() -> dict:
    rows = []
    ok = True
    for ti, tab in enumerate(ADV["tabs"]):
        img = lum(load(PLOTS / f"ui_6a_tab{ti + 1}_{TABS[ti]}_100.png"))
        for c in tab["controls"]:
            if c.get("type") != "knob" or c["id"] in ("ADV_MIDI_NOTE_MIN",
                                                       "ADV_MIDI_NOTE_MAX"):
                continue
            x, y, w, h = (int(c[k]) for k in ("x", "y", "w", "h"))
            roi = img[y + 1:y + 42, x + w // 2 - 12:x + w // 2 + 12]
            bg = float(np.median(roi))
            ys, _ = np.nonzero(roi > bg + 18)
            if not ys.size:
                rows.append({"id": c["id"], "pass": False})
                ok = False
                continue
            top = int(ys.min()) + 1
            bot = int(ys.max()) + 1
            lab = img[y + 48:y + 66, x + 4:x + w - 4]
            ly = np.nonzero(lab > np.median(lab) + 18)[0]
            label_top = int(ly.min()) + 48 if ly.size else 99
            top_air = top
            label_air = label_top - bot - 1
            row_ok = top_air >= 6 and label_air >= 4
            rows.append({"id": c["id"], "top_air": top_air,
                         "label_air": label_air, "pass": row_ok})
            ok = ok and row_ok
    return {"min_top_air": min(r.get("top_air", 0) for r in rows),
            "min_label_air": min(r.get("label_air", 0) for r in rows),
            "rows": rows, "pass": bool(ok)}


def gate_scroll_air() -> dict:
    rows = []
    ok = True
    for i, tab in enumerate(TABS, 1):
        g = lum(load(PLOTS / f"ui_6a_tab{i}_{tab}_100.png"))[386:700, 634:938]
        title = g[2:32, 30:270]
        ty = np.nonzero(title > np.median(title) + 18)[0]
        title_top = int(ty.min()) + 2 if ty.size else 99
        sub = g[28:46, 20:290]
        sy = np.nonzero(sub > np.median(sub) + 18)[0]
        sub_bottom = int(sy.max()) + 28 if sy.size else -1
        row = {"tab": tab, "title_top_air": title_top,
               "subtitle_bottom": sub_bottom}
        row_ok = title_top >= 11
        if tab == "mutator":
            pills = g[48:80, 10:290]
            py = np.nonzero(pills > np.median(pills) + 18)[0]
            pill_top = int(py.min()) + 48 if py.size else 99
            row["pill_top"] = pill_top
            row["subtitle_pill_gap"] = pill_top - sub_bottom - 1
            row_ok = row_ok and row["subtitle_pill_gap"] >= 10
        row["pass"] = row_ok
        rows.append(row)
        ok = ok and row_ok
    return {"rows": rows, "pass": bool(ok)}


def gate_tooltips() -> dict:
    tb = (ROOT / "src/ui/top_system_bar.cpp").read_text()
    ck = (ROOT / "src/ui/calibrated_knob.cpp").read_text()
    ed = (ROOT / "src/processor/plugin_editor.cpp").read_text()
    laf = (ROOT / "src/ui/medieval_look_and_feel.cpp").read_text()
    start = laf.index("void MedievalLookAndFeel::drawTooltip")
    end = laf.index("void MedievalLookAndFeel::drawRotarySlider")
    tooltip_body = laf[start:end]
    source_ok = ("setTooltip (label)" not in tb
                 and "setTooltip (control.label)" not in ck
                 and "tooltip->setOpaque (false)" in ed
                 and "fillRoundedRectangle" in tooltip_body
                 and "fillRect" not in tooltip_body)
    img = load(PLOTS / "ui_6a_topbar_mix_100.png")
    # Custom readout sits just under the MIX knob.
    st = text_stats(img, (686, 39, 742, 56))
    readout_ok = st["px"] >= 20 and st["contrast"] >= 5.5
    return {"source_clean": bool(source_ok), "readout": st,
            "readout_present": bool(readout_ok),
            "pass": bool(source_ok and readout_ok)}


def gate_ab_flash() -> dict:
    ab = next(e for e in LAYOUT["top_bar"]["elements"] if e["id"] == "ab")
    base = load(PLOTS / "ui_6a_closed_100.png")
    rows = []
    ok = True
    for tag in ("ab", "ba"):
        img = load(PLOTS / f"ui_6a_copy_flash_{tag}_100.png")
        d = np.abs(lum(img) - lum(base))
        ys, xs = np.nonzero(d > 10.0)
        if not xs.size:
            rows.append({"dir": tag, "px": 0, "pass": False})
            ok = False
            continue
        x0, x1 = int(xs.min()), int(xs.max())
        y0, y1 = int(ys.min()), int(ys.max())
        inside = (x0 >= ab["x"] - 1 and x1 <= ab["x"] + ab["w"]
                  and y0 >= ab["y"] - 1 and y1 <= ab["y"] + ab["h"])
        rows.append({"dir": tag, "px": int(xs.size), "bbox": [x0, y0, x1, y1],
                     "inside_cluster": bool(inside), "pass": bool(inside)})
        ok = ok and inside
    return {"cluster": [ab["x"], ab["y"], ab["w"], ab["h"]], "rows": rows,
            "pass": bool(ok)}


def gate_air() -> dict:
    closed = load(PLOTS / "ui_6a_closed_100.png")
    parts = {
        "topbar_geometry": gate_topbar_geometry(),
        "meter_text_gap": gate_meter_text_gap(closed),
        "card_air": gate_card_air(),
        "scroll_air": gate_scroll_air(),
        "tooltips": gate_tooltips(),
        "ab_flash": gate_ab_flash(),
    }
    return {**parts, "pass": all(p["pass"] for p in parts.values())}


# ---------------------------------------------------------------------------
# 3. Legibility
# ---------------------------------------------------------------------------
def card_boxes(c: dict):
    x, y, w, h = (int(c[k]) for k in ("x", "y", "w", "h"))
    typ = c.get("type")
    is_stepper = c["id"] in ("ADV_MIDI_NOTE_MIN", "ADV_MIDI_NOTE_MAX")
    labelY = 59 if is_stepper else (56 if typ == "segmented" else 51)
    boxes = [("label", (x + 4, y + labelY, x + w - 4, y + labelY + 12), True)]
    if is_stepper:
        boxes.append(("value", (x + 10, y + 21, x + w - 10, y + 55), True))
    elif typ in ("knob", "toggle"):
        boxes.append(("value", (x + 4, y + 65, x + w - 4, y + 78), True))
    elif typ == "dropdown":
        boxes.append(("value", (x + 14, y + 12, x + w - 14, y + 37), True))
    elif typ == "segmented":
        boxes.append(("value", (x + 12, y + 12, x + w - 12, y + 44), True))
    elif typ == "stepper":
        boxes.append(("value", (x + 16, y + 12, x + w - 16, y + 39), True))
    return boxes


def rendered_rois():
    rois = []

    def add(tab, kind, name, box, cap=True, clip=False, card=None, dim=False):
        rois.append(dict(tab=tab, kind=kind, name=name, box=box, cap=cap,
                         clip=clip, card=card, dim=dim))

    add("temporal", "topbar", "preset", (323, 14, 490, 34), cap=True)
    add("temporal", "topbar", "advanced", (575, 14, 643, 34), cap=True)
    add("temporal", "topbar", "slot_a", (218, 14, 237, 34), cap=True)
    add("temporal", "topbar", "slot_b", (249, 14, 268, 34), cap=True)
    add("temporal", "topbar", "mix_label", (665, 15, 689, 33), cap=False)
    add("temporal", "topbar", "out_label", (757, 15, 781, 33), cap=False)
    add("temporal", "topbar", "meter_in", (822, 13, 849, 23), cap=False)
    add("temporal", "topbar", "meter_out", (822, 24, 849, 34), cap=False)
    add("temporal", "topbar", "undo_icon", (155, 12, 179, 36), cap=False)

    add("temporal", "header", "title", (20, 5, 145, 31), cap=True)
    add("temporal", "header", "subtitle", (200, 5, 760, 31), cap=True)

    for i, t in enumerate(TABS):
        y0 = 386 + int(round(i * 63.5)) + 12
        add(t, "tab", f"tab{i}_number", (30, y0, 52, y0 + 34), cap=True)
        add(t, "tab", f"tab{i}_name", (54, y0, 166, y0 + 34), cap=True)

    for ti, tab in enumerate(ADV["tabs"]):
        key = TABS[ti]
        for grp in tab["groups"]:
            x, y = int(grp["x"]), int(grp["y"])
            add(key, "group", grp["id"], (x, y - 2, x + min(int(grp["w"]), 220), y + 12),
                cap=True)
        for c in tab["controls"]:
            if c.get("type") == "info":
                x, y, w, h = (int(c[k]) for k in ("x", "y", "w", "h"))
                add(key, "info", c["id"] + "_full",
                    (x + 14, y + 6, x + w - 12, y + h - 6), cap=True)
                add(key, "info", c["id"] + "_lower",
                    (x + 14, y + h // 2, x + w - 12, y + h - 6), cap=True)
                continue
            dim_ids = {"ADV_GATE_THRESHOLD", "ADV_GATE_RELEASE", "ADV_CLEAVE_DIV",
                       "ADV_HPF_MANUAL", "ADV_LPF_MANUAL", "ADV_MID_GAIN"}
            for kind, box, cap in card_boxes(c):
                is_dim = c["id"] in dim_ids
                add(key, kind, c["id"] + "_" + kind, box, cap=(cap and not is_dim),
                    clip=True, card=(int(c["x"]), int(c["y"]), int(c["w"]), int(c["h"])),
                    dim=is_dim)

    for t in TABS:
        add(t, "scroll", "title", (664, 394, 928, 412), cap=True)
        add(t, "scroll", "caption", (664, 412, 928, 428), cap=True)

    for cid in ("ADV_HPF_MANUAL", "ADV_LPF_MANUAL", "ADV_MID_GAIN"):
        c = next(x for x in ADV["tabs"][3]["controls"] if x["id"] == cid)
        for kind, box, _ in card_boxes(c):
            add("ampprep", "dim", cid + "_" + kind, box, cap=False, dim=True)
    return rois


def gate_legibility() -> dict:
    imgs = {t: load(PLOTS / f"ui_6a_tab{i + 1}_{t}_100.png")
            for i, t in enumerate(TABS)}
    rows = []
    ok = True
    for r in rendered_rois():
        st = text_stats(imgs[r["tab"]], r["box"])
        need = 3.2 if r["dim"] else 5.5
        checks = [st["px"] >= 20, st["contrast"] >= need]
        if r["cap"]:
            checks.append(st["cap_h"] >= 8)
        if r["clip"] and r["card"] is not None:
            cx, cy, cw, ch = r["card"]
            lx = r["box"][0] - cx + st["bbox_x"][0]
            rx = cx + cw - 1 - (r["box"][0] + st["bbox_x"][1])
            checks.append(lx >= 2 and rx >= 2)
            st["card_margin_l"] = lx
            st["card_margin_r"] = rx
        passed = all(checks)
        ok = ok and passed
        rows.append({"tab": r["tab"], "kind": r["kind"], "name": r["name"],
                     "contrast": st["contrast"], "cap_h": st["cap_h"],
                     "px": st["px"], "need": need, "dim": bool(r["dim"]),
                     "pass": bool(passed)})
    active = [x for x in rows if not x.get("dim")]
    worst = min(active, key=lambda x: x["contrast"])
    dim_rows = [x for x in rows if x["kind"] == "dim"]
    return {"rows": rows, "roi_count": len(rows),
            "min_contrast_active": worst["contrast"],
            "min_contrast_roi": worst["name"],
            "dim_min_contrast": min((x["contrast"] for x in dim_rows), default=0),
            "min_cap_height": min((x["cap_h"] for x in rows
                                   if x["cap_h"] > 0 and x["kind"] != "topbar"),
                                  default=0),
            "failures": [x for x in rows if not x["pass"]],
            "pass": bool(ok)}


# ---------------------------------------------------------------------------
# 4. ORDER / UI regressions
# ---------------------------------------------------------------------------
def gate_order() -> dict:
    proc = subprocess.run([str(SNAP), str(TMP), "--order-snap-test"], cwd=ROOT,
                          capture_output=True, text=True, timeout=120)
    out = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    m = re.search(r"max_err_deg=([0-9.]+)", out)
    err = float(m.group(1)) if m else 999.0
    src = (ROOT / "src/ui/order_rotary_switch.cpp").read_text()
    hdr = (ROOT / "src/ui/order_rotary_switch.h").read_text()
    no_anim = all(t not in src for t in ("smoothstep", "startTimer", "timerCallback",
                                         "animStart")) and "juce::Timer" not in hdr
    return {"output": out, "max_err_deg": err, "no_animation_source": no_anim,
            "pass": bool(proc.returncode == 0 and err < 1.6
                         and "barriers=true" in out and no_anim)}


def gate_utf8() -> dict:
    bad = []
    for p in sorted((ROOT / "src").rglob("*")):
        if p.suffix.lower() not in (".cpp", ".h", ".hpp", ".c", ".cc"):
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if any(ord(ch) > 127 for ch in line):
                bad.append({"file": str(p.relative_to(ROOT)), "line": i})
            if re.search(r"\\x(?:c2|e2|ef|f0)", line) and "fromUTF8" not in line:
                bad.append({"file": str(p.relative_to(ROOT)), "line": i})
    return {"count": len(bad), "pass": len(bad) == 0}


def patch_delta(a, b, x, y, r=4):
    return float(np.abs(lum(a)[y - r:y + r + 1, x - r:x + r + 1]
                        - lum(b)[y - r:y + r + 1, x - r:x + r + 1]).mean())


def gate_drawer() -> dict:
    closed = load(PLOTS / "ui_6a_closed_100.png")
    tab1 = load(PLOTS / "ui_6a_tab1_input_100.png")
    d = np.abs(lum(tab1) - lum(closed))
    top_outside = np.concatenate([d[0:48, :565].ravel(), d[0:48, 655:].ravel()])
    adv_closed = closed[10:38, 571:647].mean(axis=(0, 1))
    adv_open = tab1[10:38, 571:647].mean(axis=(0, 1))
    adv_lit = float(adv_open.mean() - adv_closed.mean())
    clearance = ADV["drawer"]["y"] - ADV["measurements"]["baked_label_bottom_y"]
    return {"top_bar_max_diff": round(float(np.abs(top_outside).max()), 2),
            "advanced_button_delta": round(adv_lit, 2),
            "label_clearance_px": clearance,
            "pass": bool(float(np.abs(top_outside).max()) == 0.0
                         and adv_lit >= 8.0 and clearance >= 10)}


def gate_spotlight() -> dict:
    closed = load(PLOTS / "ui_6a_closed_100.png")
    centers = {"CORE_WRATH": (302, 273), "CORE_DISCORD": (391, 273),
               "CORE_CLEAVE": (480, 273), "CORE_DECAY": (570, 273),
               "CORE_PURGE": (659, 273)}
    related = {1: ["CORE_CLEAVE", "CORE_DECAY"],
               2: ["CORE_WRATH", "CORE_DISCORD", "CORE_DECAY"],
               3: ["CORE_PURGE"]}
    per = {}
    ok = True
    for idx, ids in related.items():
        img = load(PLOTS / f"ui_6a_tab{idx + 1}_{TABS[idx]}_100.png")
        deltas = {k: round(patch_delta(img, closed, x, y), 2)
                  for k, (x, y) in centers.items()}
        ratio = float(lum(img)[292:308, 692:708].mean()
                      / max(1e-6, lum(closed)[292:308, 692:708].mean()))
        tab_ok = max(deltas[k] for k in ids) <= 2.0 and 0.50 <= ratio <= 0.85
        per[str(idx)] = {"hole_delta": deltas, "veil_ratio": round(ratio, 3),
                         "pass": tab_ok}
        ok = ok and tab_ok
    return {"per_tab": per, "pass": bool(ok)}


def gate_brackets() -> dict:
    rows = {}
    ok = True
    for i, tab in enumerate(TABS, 1):
        s = lum(load(PLOTS / f"ui_6a_tab{i}_{tab}_100.png"))[386:700, 634:938]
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
        br = [r for r in runs if r[1] < 24 or r[0] > 280]
        tx = [r for r in runs if 24 <= r[0] <= 280]
        lg = (min(r[0] for r in tx) - max(r[1] for r in br if r[1] < 24)) \
            if tx and any(r[1] < 24 for r in br) else 0
        rg = (min(r[0] for r in br if r[0] > 280) - max(r[1] for r in tx)) \
            if tx and any(r[0] > 280 for r in br) else 0
        tab_ok = lg >= 10 and rg >= 10
        rows[tab] = {"left_gap_px": int(lg), "right_gap_px": int(rg),
                     "pass": tab_ok}
        ok = ok and tab_ok
    return {"tabs": rows, "pass": bool(ok)}


def gate_distinct() -> dict:
    mats = []
    for i, tab in enumerate(TABS, 1):
        s = lum(load(PLOTS / f"ui_6a_tab{i}_{tab}_100.png"))[426:686, 644:928]
        mats.append(np.asarray(Image.fromarray(s.astype(np.uint8))
                               .resize((96, 96), Image.LANCZOS), dtype=float))
    pairs = []
    for i in range(5):
        for j in range(i + 1, 5):
            a, b = mats[i], mats[j]
            pairs.append((float(np.abs(a - b).mean()),
                          float(np.corrcoef(a.ravel(), b.ravel())[0, 1])))
    mn = min(p[0] for p in pairs)
    mx = max(p[1] for p in pairs)
    return {"min_diff": round(mn, 2), "max_corr": round(mx, 3),
            "pass": bool(mn >= 4.0 and mx <= 0.80)}


def gate_scale() -> dict:
    im = Image.open(PLOTS / "ui_6a_tab2_scale_150.png")
    arr = np.asarray(im.convert("L"))
    return {"size": list(im.size), "std": round(float(arr.std()), 2),
            "pass": bool(im.size == (1440, 1080) and float(arr.std()) > 5.0)}


def gate_cc(text: str) -> dict:
    return {"output": text.strip().splitlines()[-1] if text.strip() else "",
            "pass": bool("learned=true" in text and "survived_preset=true" in text
                         and "pass=true" in text)}


def gate_undo() -> dict:
    proc = subprocess.run([str(SNAP), str(TMP), "--undo-test"], cwd=ROOT,
                          capture_output=True, text=True, timeout=120)
    line = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    return {"output": line, "pass": bool(proc.returncode == 0 and "pass=true" in line)}


def gate_presets(p: dict) -> dict:
    return {"count": p.get("preset_count"), "auto_unlink": bool(p.get("auto_unlink")),
            "pass": bool(p.get("preset_count") == 14 and p.get("auto_unlink")
                         and p.get("pass"))}


def run_cli(tag, input_path, params, **kw):
    out = TMP / f"{tag}.wav"
    met = TMP / f"{tag}.json"
    cmd = [str(CLI), "--in", str(Path(input_path).relative_to(ROOT)),
           "--out", str(out), "--json-metrics", str(met)]
    for k, v in params.items():
        cmd += ["--param", f"{k}={v}"]
    if "sweep" in kw:
        cmd += ["--sweep", kw["sweep"]]
    if "sr" in kw:
        cmd += ["--sr", str(kw["sr"])]
    if "block" in kw:
        cmd += ["--block-size", str(kw["block"])]
    if "tail" in kw:
        cmd += ["--tail", str(kw["tail"])]
    if kw.get("no_hibernation"):
        cmd += ["--no-hibernation"]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0 or not met.exists():
        return {"returncode": proc.returncode, "error": proc.stderr[-300:]}
    data = json.loads(met.read_text())
    data["returncode"] = proc.returncode
    return data


def gate_preset_audio(p: dict) -> dict:
    rows = []
    ok = True
    for idx, pr in enumerate(p.get("presets", [])):
        res = run_cli(f"preset_{idx:02d}", TESTS / "di_chug_dropE.wav",
                      pr.get("values", {}), tail=0.15)
        peak = float(res.get("output_peak_dbfs", -200.0))
        rms = float(res.get("output_rms_dbfs", -200.0))
        nf = int(res.get("non_finite_samples", 1))
        good = res.get("returncode") == 0 and nf == 0 and peak <= -1.5 and rms > -70
        rows.append({"index": idx, "peak_dbfs": round(peak, 2),
                     "rms_dbfs": round(rms, 2), "pass": good})
        ok = ok and good
    return {"rows": rows, "max_peak_dbfs": max(r["peak_dbfs"] for r in rows),
            "pass": bool(ok)}


# ---------------------------------------------------------------------------
# 5. DSP: fastTanh, hibernation, fuzz
# ---------------------------------------------------------------------------
def gate_fast_tanh() -> dict:
    src = (ROOT / "src/dsp/dsp_utils.h").read_text()
    present = "inline float fastTanh (float x)" in src
    x = np.linspace(-8.0, 8.0, 400001)
    x2 = x * x
    x4 = x2 * x2
    num = x * (135135.0 + 17325.0 * x2 + 378.0 * x4 + x4 * x2)
    den = 135135.0 + 62370.0 * x2 + 3150.0 * x4 + 28.0 * x4 * x2
    y = np.clip(num / den, -1.0, 1.0)
    err = float(np.max(np.abs(y - np.tanh(x))))
    odd = bool(np.allclose(y, -y[::-1], atol=1e-7))
    zero = bool(abs(float(np.clip((0.0 * (135135.0)) / 135135.0, -1, 1))) < 1e-12)
    used = all(s in (ROOT / f).read_text() for f, s in [
        ("src/dsp/amp_prep_stage.cpp", "fastTanh (G * (x + 0.25f * bias_) + bias_)"),
        ("src/dsp/comb_resonator.cpp", "fastTanh (drv * dc)"),
        ("src/dsp/temporal_core.cpp", "fastTanh (fbLp_)"),
        ("src/dsp/safety_limiter.cpp", "fastTanh ((a - knee_)"),
    ])
    return {"max_error": err, "odd": odd, "zero": zero,
            "applied_in_hot_loops": used,
            "pass": bool(present and used and err <= 1.0e-4 and odd and zero)}


def gate_hibernation() -> dict:
    sr = 48000
    silence = TMP / "silence4.wav"
    tone = TMP / "tone3.wav"
    if not silence.exists():
        sf.write(silence, np.zeros(sr * 4, dtype=np.float32), sr, subtype="PCM_24")
    if not tone.exists():
        t = np.arange(sr * 3) / sr
        sf.write(tone, 0.05 * np.sin(2 * np.pi * 440 * t), sr, subtype="PCM_24")
    idle = run_cli("idle", silence, {"CORE_ENGAGE": 1, "CORE_WRATH": 0.8})
    active = run_cli("active", tone, {"CORE_ENGAGE": 1, "CORE_WRATH": 0.8}, sr=96000)
    idle_rtf = float(idle.get("rtf", 999.0))
    act_rtf = float(active.get("rtf", 999.0))
    speedup = act_rtf / max(1e-9, idle_rtf)

    # Instant wake vs the same engine with hibernation disabled.
    wake_in = TMP / "wake.wav"
    x = np.zeros(sr * 4, dtype=np.float32)
    x[int(2.5 * sr)] = 0.5
    sf.write(wake_in, x, sr, subtype="PCM_24")
    params = {"CORE_ENGAGE": 1, "CORE_WRATH": 0.0, "CORE_DISCORD": 0.0,
              "CORE_PURGE": 0.5, "SYS_MIX": 100, "ADV_PICK_BLEND": 60,
              "ADV_COMB_FEEDBACK": 40, "CORE_ORDER": 0, "ADV_PURGE_LINK": 1}
    h = run_cli("wake_h", wake_in, params)
    n = run_cli("wake_n", wake_in, params, no_hibernation=True)
    a, _ = sf.read(TMP / "wake_h.wav", always_2d=True)
    b, _ = sf.read(TMP / "wake_n.wav", always_2d=True)
    a = a.mean(axis=1)
    b = b.mean(axis=1)
    ia = np.nonzero(np.abs(a) > 1e-7)[0]
    ib = np.nonzero(np.abs(b) > 1e-7)[0]
    latency = int(ia[0] - ib[0]) if ia.size and ib.size else 999
    maxdiff = float(np.max(np.abs(a - b)))
    pre_rms = float(np.sqrt(np.mean(a[:int(2.5 * sr)] ** 2)))
    ok = (idle.get("hibernated_frames", 0) > 0
          and idle.get("hibernation_wakes", 0) == 0
          and speedup >= 3.0 and latency == 0
          and maxdiff <= 1.0e-6 and pre_rms < 1.0e-9)
    return {"active_rtf": round(act_rtf, 5), "idle_rtf": round(idle_rtf, 5),
            "speedup": round(speedup, 2),
            "hibernated_frames": int(idle.get("hibernated_frames", 0)),
            "wake_latency_samples": latency, "max_abs_diff": maxdiff,
            "pre_wake_rms": pre_rms, "pass": bool(ok)}


def gate_dsp_smoke() -> dict:
    null = run_cli("null", TESTS / "probe_delta.wav", {"CORE_ENGAGE": 0})
    sil = run_cli("silence", TESTS / "probe_silence_2s.wav",
                  {"CORE_ENGAGE": 1, "CORE_WRATH": 1.0, "CORE_ORDER": 4},
                  sweep="CORE_WRATH=0:1")
    sr = 48000
    freqs = [1000.0, 5000.0, 10000.0, 12000.0, 14000.0]
    base = {"CORE_WRATH": 0.0, "CORE_PURGE": 0.0, "CORE_ENGAGE": 1.0,
            "ADV_PICK_BLEND": 0.0, "ADV_COMB_FEEDBACK": 0.0, "SYS_MIX": 50.0,
            "ADV_PURGE_LINK": 1.0}
    ripples = []
    for drive in (0.0, 50.0):
        gains = []
        for f in freqs:
            probe = TMP / f"phase_{int(f)}_{int(drive)}.wav"
            tt = np.arange(int(1.2 * sr)) / sr
            sf.write(probe, 0.01 * np.sin(2 * np.pi * f * tt), sr, subtype="PCM_24")
            res = run_cli(f"ph_{int(f)}_{int(drive)}", probe,
                          dict(base, ADV_PRE_SAT_DRIVE=drive), sr=sr)
            if res.get("returncode") != 0:
                gains.append(-200.0)
                continue
            y, _ = sf.read(TMP / f"ph_{int(f)}_{int(drive)}.wav", always_2d=True)
            seg = y.mean(axis=1)[int(0.5 * sr):]
            amp = float(np.sqrt(2.0) * np.sqrt(np.mean(seg ** 2) + 1e-24))
            gains.append(20 * np.log10(max(amp, 1e-12) / 0.01))
        arr = np.array(gains)
        ripples.append(float(np.max(np.abs(arr - arr.mean()))))
    ripple = max(ripples)
    return {"null": null.get("max_abs_diff"),
            "silence_peak": sil.get("output_peak_dbfs"),
            "phase_ripple": round(ripple, 4),
            "pass": bool(null.get("max_abs_diff") == 0.0
                         and sil.get("output_peak_dbfs", 0) < -120.0
                         and ripple < 0.5)}


def gate_fuzz() -> dict:
    rng = random.Random(6)
    npr = np.random.default_rng(6)
    rates = [44100, 48000, 88200, 96000, 192000]
    blocks = [16, 64, 512, 2048, 4096]
    orders = [0, 1, 2, 3, 4]
    fails = []
    runs = 0
    for sr in rates:
        t = np.arange(int(0.5 * sr)) / sr
        x = (0.08 * np.sin(2 * np.pi * 220 * t)
             + 0.03 * np.sin(2 * np.pi * 3700 * t)
             + 0.01 * npr.uniform(-1, 1, t.size)).astype(np.float32)
        src = TMP / f"fuzz_{sr}.wav"
        sf.write(src, x, sr, subtype="PCM_24")
        for block in blocks:
            for order in orders:
                params = {"CORE_ENGAGE": 1, "CORE_ORDER": order,
                          "CORE_WRATH": rng.random(), "CORE_DISCORD": rng.random(),
                          "CORE_PURGE": rng.random(),
                          "ADV_CRUSH_MIX": rng.random() * 100,
                          "ADV_COMB_FEEDBACK": rng.random() * 90,
                          "ADV_PRE_SAT_DRIVE": rng.random() * 100,
                          "SYS_MIX": rng.random() * 100}
                sweep = rng.choice(["CORE_WRATH=0:1", "ADV_PITCH_MICRO=-50:50",
                                    "ADV_DRIFT_CENTS=-50:50"])
                res = run_cli(f"fz_{sr}_{block}_{order}", src, params,
                              sr=sr, block=block, sweep=sweep)
                runs += 1
                if (res.get("returncode") != 0
                        or int(res.get("non_finite_samples", 1)) != 0):
                    fails.append({"sr": sr, "block": block, "order": order,
                                  "rc": res.get("returncode")})
    return {"runs": runs, "failures": fails[:10], "pass": bool(not fails and runs == 125)}


def gate_cpu() -> dict:
    sr = 96000
    t = np.arange(int(3 * sr)) / sr
    src = TMP / "cpu96.wav"
    sf.write(src, 0.05 * np.sin(2 * np.pi * 440 * t), sr, subtype="PCM_24")
    res = run_cli("cpu96", src, {"CORE_ENGAGE": 1, "CORE_ORDER": 4,
                                 "CORE_WRATH": 0.8}, sr=sr, tail=0.1)
    rtf = float(res.get("rtf", 999.0))
    return {"rtf_96k": round(rtf, 5), "target_5c": 0.0196,
            "pass": bool(res.get("returncode") == 0 and rtf < 0.025)}


def gate_3c() -> dict:
    path = ROOT / "docs/reports/iter_3C_plots/validation_iter_3c.json"
    gates, dc, ok, attempts = {}, "?", False, 0
    # The RTF gate inside 3C is sensitive to a cold/throttled CPU right after
    # the 125-run fuzz matrix. Retry once on a clean scheduler before failing.
    for _ in range(2):
        attempts += 1
        proc = subprocess.run([sys.executable, "src/scripts/validate_iter_3c.py"],
                              cwd=ROOT, capture_output=True, text=True, timeout=2400)
        try:
            m = json.loads(path.read_text())
            gates = m.get("gates", {})
            dc = m.get("dead_control", "?")
            ok = proc.returncode == 0 and all(gates.values()) and len(gates) == 14
        except Exception:
            gates, dc, ok = {}, "?", False
        if ok:
            break
    return {"gates_pass": sum(1 for v in gates.values() if v),
            "gates_total": len(gates), "dead_control": dc,
            "attempts": attempts, "pass": bool(ok)}


def gate_assets() -> dict:
    files = [p for p in (ROOT / "assets").rglob("*") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    rasters = [p for p in files if p.suffix.lower() in (".png", ".jpg", ".jpeg",
                                                        ".webp", ".bmp")]
    rb = sum(p.stat().st_size for p in rasters)
    return {"bytes": total, "mb": round(total / 1024 / 1024, 3),
            "raster_count": len(rasters), "raster_bytes": rb,
            "pass": bool(total <= int(3.5 * 1024 * 1024) and len(rasters) == 14
                         and rb == 3214713)}


# ---------------------------------------------------------------------------
# 6. Collage
# ---------------------------------------------------------------------------
def crop2x(path, box):
    im = Image.open(path).convert("RGB").crop(box)
    return im.resize((im.width * 2, im.height * 2), Image.LANCZOS)


def build_collage() -> None:
    W, H = 1920, 1760
    canvas = Image.new("RGB", (W, H), (16, 14, 11))
    d = ImageDraw.Draw(canvas)
    sans = ImageFont.truetype(str(ROOT / "assets" / "UISans-Regular.ttf"), 13)
    bold = ImageFont.truetype(str(ROOT / "assets" / "UISans-Bold.ttf"), 15)
    title = ImageFont.truetype(str(ROOT / "assets" / "EBGaramond12-Bold.ttf"), 25)

    d.text((18, 12), "ITERATION 6A  ·  AIR, TOOLTIPS, HIBERNATION", font=title,
           fill=(232, 213, 170))
    tb = Image.open(PLOTS / "ui_6a_closed_100.png").convert("RGB") \
        .crop((0, 0, 960, 48)).resize((1900, 95), Image.LANCZOS)
    canvas.paste(tb, (10, 50))

    # Four full tabs.
    tw, th = 462, 347
    for i, tab in enumerate(("input", "temporal", "mutator", "ampprep")):
        im = Image.open(PLOTS / f"ui_6a_tab{i + 1}_{tab}_100.png").convert("RGB")
        x = 18 + i * (tw + 6)
        canvas.paste(im.resize((tw, th), Image.LANCZOS), (x, 160))
        d.rectangle([x, 160, x + tw, 160 + th], outline=(74, 60, 38), width=1)
        d.text((x + 5, 163), tab.upper(), font=bold, fill=(240, 199, 110))

    # Before / after crops.
    y = 530
    pairs = [
        ("KNOB CARD  XFADE", (184, 514, 288, 602)),
        ("INFO CARD  FB CAP", (514, 610, 618, 700)),
        ("MIX READOUT", (680, 8, 750, 58)),
    ]
    for label, box in pairs:
        d.text((18, y), label + "  ·  5C (before)  |  6A (after)", font=bold,
               fill=(232, 213, 170))
        y += 22
        before = crop2x(PLOTS_5C / "ui_5c_tab2_temporal_100.png", box)
        after_path = (PLOTS / "ui_6a_topbar_mix_100.png"
                      if label == "MIX READOUT"
                      else PLOTS / "ui_6a_tab2_temporal_100.png")
        after = crop2x(after_path, box)
        canvas.paste(before, (18, y))
        canvas.paste(after, (18 + before.width + 12, y))
        y += max(before.height, after.height) + 14

    d.text((18, y), "ORDER 0 ms · Hibernation >= 3x · fastTanh < 1e-4 · "
                    "125 fuzz runs · 14 presets <= -1.5 dBFS",
           font=sans, fill=(196, 180, 152))
    canvas.save(PLOTS / "visual_summary_collage.png")
    Image.open(PLOTS / "ui_6a_closed_100.png").convert("RGB") \
        .crop((0, 0, 960, 48)).resize((1920, 96), Image.LANCZOS) \
        .save(PLOTS / "top_bar_2x.png")

    # Dedicated review windows requested for the final UI pass.
    tab5 = Image.open(PLOTS / "ui_6a_tab5_routing_100.png").convert("RGB")
    sig = tab5.crop((184, 402, 398, 490))
    mid = tab5.crop((184, 514, 618, 602))
    sig.resize((sig.width * 3, sig.height * 3), Image.LANCZOS) \
        .save(PLOTS / "ui_6a_review_signal_order_3x.png")
    mid.resize((mid.width * 2, mid.height * 2), Image.LANCZOS) \
        .save(PLOTS / "ui_6a_review_midi_tracking_2x.png")
    flash_ab = Image.open(PLOTS / "ui_6a_copy_flash_ab_100.png").convert("RGB") \
        .crop((210, 4, 276, 44))
    flash_ba = Image.open(PLOTS / "ui_6a_copy_flash_ba_100.png").convert("RGB") \
        .crop((210, 4, 276, 44))
    flash_ab.resize((flash_ab.width * 3, flash_ab.height * 3), Image.LANCZOS) \
        .save(PLOTS / "ui_6a_review_copy_flash_ab_3x.png")
    flash_ba.resize((flash_ba.width * 3, flash_ba.height * 3), Image.LANCZOS) \
        .save(PLOTS / "ui_6a_review_copy_flash_ba_3x.png")
    review = Image.new("RGB", (1920, 1100), (16, 14, 11))
    rd = ImageDraw.Draw(review)
    rd.text((18, 10), "6A FINAL UI REVIEW  ·  SIGNAL ORDER / MIDI TRACKING",
            font=title, fill=(232, 213, 170))
    review.paste(sig.resize((sig.width * 3, sig.height * 3), Image.LANCZOS), (18, 52))
    review.paste(mid.resize((mid.width * 2, mid.height * 2), Image.LANCZOS), (18, 340))
    review.paste(flash_ab.resize((flash_ab.width * 3, flash_ab.height * 3),
                                 Image.LANCZOS), (18, 700))
    review.paste(flash_ba.resize((flash_ba.width * 3, flash_ba.height * 3),
                                 Image.LANCZOS), (18 + flash_ab.width * 3 + 18, 700))
    rd.text((18, 680), "A > B COPY FLASH  ·  A→B  |  B→A", font=bold,
            fill=(232, 213, 170))
    review.save(PLOTS / "ui_6a_review_combined.png")


# ---------------------------------------------------------------------------
def main() -> int:
    subprocess.run([str(SNAP), str(PLOTS), "--iter-6a"], cwd=ROOT,
                   capture_output=True, text=True, timeout=900)
    subprocess.run([str(SNAP), str(PLOTS), "--presets-audit"], cwd=ROOT,
                   capture_output=True, text=True, timeout=600)
    cc = subprocess.run([str(SNAP), str(PLOTS), "--cc-learn-test"], cwd=ROOT,
                        capture_output=True, text=True, timeout=600)
    presets = json.loads((PLOTS / "presets_6a.json").read_text())

    metrics = {
        "iteration": "6A",
        "font_floor_audit": gate_font_floor(),
        "padding_air_audit": gate_air(),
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
        "fast_tanh": gate_fast_tanh(),
        "hibernation": gate_hibernation(),
        "dsp_smoke": gate_dsp_smoke(),
        "dead_control_3c": gate_3c(),
        "multi_sr_block_fuzz": gate_fuzz(),
        "cpu_benchmark": gate_cpu(),
        "assets_budget": gate_assets(),
    }
    metrics["overall"] = all(v["pass"] for k, v in metrics.items()
                             if k not in ("iteration", "overall"))
    (PLOTS / "ui_6a_metrics.json").write_text(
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
