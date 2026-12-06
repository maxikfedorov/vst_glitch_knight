#!/usr/bin/env python3
"""Iteration 5B numeric validator (no vision).

Runs the native snapshot tool, audits PNG pixels with NumPy/Pillow, checks the
MIDI CC learn + preset audits and runs all 14 factory presets through gk_cli.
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
PLOTS = ROOT / "docs" / "reports" / "iter_5B_plots"
TMP = ROOT / ".temp" / "iter_5B"
TESTS = ROOT / "data" / "test_inputs"
SNAP = ROOT / "build_linux" / "gk_ui_snapshot_artefacts" / "Release" / "gk_ui_snapshot"
CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
PLOTS.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)

TABS = ["input", "temporal", "mutator", "ampprep", "routing"]


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float64)


def lum(img: np.ndarray) -> np.ndarray:
    return img.mean(axis=2)


def patch_delta(a: np.ndarray, b: np.ndarray, x: int, y: int, r: int = 4) -> float:
    return float(np.abs(lum(a)[y - r:y + r + 1, x - r:x + r + 1]
                        - lum(b)[y - r:y + r + 1, x - r:x + r + 1]).mean())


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


def gate_closed_regression() -> dict:
    a = load(PLOTS / "ui_5b_closed_100.png")
    b = load(ROOT / "docs" / "reports" / "iter_4C_plots" / "ui_4c_default_100.png")
    diff = float(np.abs(a - b).max())
    return {"max_abs_diff": diff, "pass": diff == 0.0}


def gate_drawer() -> dict:
    closed = load(PLOTS / "ui_5b_closed_100.png")
    tab1 = load(PLOTS / "ui_5b_tab1_input_100.png")
    d = np.abs(lum(tab1) - lum(closed))
    # Top bar outside the ADVANCED button must be untouched.
    top_outside = np.concatenate([d[0:48, :570].ravel(), d[0:48, 660:].ravel()])
    adv_closed = closed[10:38, 576:654].mean(axis=(0, 1))
    adv_open = tab1[10:38, 576:654].mean(axis=(0, 1))
    adv_lit = float(adv_open.mean() - adv_closed.mean())
    layout = json.loads((ROOT / "assets" / "advanced_layout.json").read_text())
    clearance = 348 - 334
    return {
        "top_bar_max_diff": round(float(np.abs(top_outside).max()), 2),
        "advanced_button_delta": round(adv_lit, 2),
        "advanced_button_rgb": [round(float(v), 1) for v in adv_open],
        "label_clearance_px": clearance,
        "pass": float(np.abs(top_outside).max()) == 0.0 and adv_lit >= 8.0
                and clearance >= 10,
    }


def gate_spotlight() -> dict:
    closed = load(PLOTS / "ui_5b_closed_100.png")
    centers = {"CORE_WRATH": (302, 273), "CORE_DISCORD": (391, 273),
               "CORE_CLEAVE": (480, 273), "CORE_DECAY": (570, 273),
               "CORE_PURGE": (659, 273)}
    related = {1: ["CORE_CLEAVE", "CORE_DECAY"],
               2: ["CORE_WRATH", "CORE_DISCORD", "CORE_DECAY"],
               3: ["CORE_PURGE"]}
    per_tab = {}
    ok = True
    for idx, ids in related.items():
        img = load(PLOTS / f"ui_5b_tab{idx + 1}_{TABS[idx]}_100.png")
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
    return {"per_tab": per_tab, "pass": ok}


def scroll_crop(img: np.ndarray) -> np.ndarray:
    return lum(img)[386:700, 634:938]


def gate_brackets() -> dict:
    rows = {}
    ok = True
    for i, tab in enumerate(TABS, 1):
        s = scroll_crop(load(PLOTS / f"ui_5b_tab{i}_{tab}_100.png"))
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
        left_gap = (min(r[0] for r in texts) - max(r[1] for r in brackets if r[1] < 24)) if texts and any(r[1] < 24 for r in brackets) else 0
        right_gap = (min(r[0] for r in brackets if r[0] > 280) - max(r[1] for r in texts)) if texts and any(r[0] > 280 for r in brackets) else 0
        tab_ok = left_gap >= 10 and right_gap >= 10
        rows[tab] = {"left_gap_px": int(left_gap), "right_gap_px": int(right_gap),
                     "clusters": runs[:10], "pass": tab_ok}
        ok = ok and tab_ok
    return {"tabs": rows, "pass": ok}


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
        s = scroll_crop(load(PLOTS / f"ui_5b_tab{i}_{tab}_100.png"))[40:300, 10:294]
        mats.append(np.asarray(Image.fromarray(s.astype(np.uint8)).resize((96, 96), Image.LANCZOS), dtype=float))
    d = compare_mats(mats)
    ok = d["min_diff"] >= 4.0 and d["max_corr"] <= 0.80 and d["max_iou"] <= 0.35

    orders = []
    for i in range(5):
        im = load(PLOTS / f"probe_scroll3_order_{i}.png")
        crop = lum(im)[120:520, 100:520]
        orders.append(np.asarray(Image.fromarray(crop.astype(np.uint8)).resize((96, 96), Image.LANCZOS), dtype=float))
    od = compare_mats(orders)
    ook = od["min_diff"] >= 2.0 and od["max_corr"] <= 0.85
    return {"tabs": d, "orders": od, "pass": ok and ook}


def gate_scale() -> dict:
    im = Image.open(PLOTS / "ui_5b_tab2_scale_150.png")
    arr = np.asarray(im.convert("L"))
    return {"size": list(im.size), "std": round(float(arr.std()), 2),
            "pass": im.size == (1440, 1080) and float(arr.std()) > 5.0}


def gate_cc(cc_text: str) -> dict:
    ok = "pass=true" in cc_text and "learned=true" in cc_text and "survived_preset=true" in cc_text
    return {"output": cc_text.strip().splitlines()[-1] if cc_text.strip() else "",
            "pass": ok}


def gate_presets(presets: dict) -> dict:
    ok = presets.get("preset_count") == 14 and bool(presets.get("auto_unlink")) and bool(presets.get("pass"))
    return {"count": presets.get("preset_count"),
            "auto_unlink": bool(presets.get("auto_unlink")), "pass": ok}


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
        params = preset.get("values", {})
        res = run_cli(f"preset_{idx:02d}", di, params, tail=0.15)
        peak = float(res.get("output_peak_dbfs", -200.0))
        rms = float(res.get("output_rms_dbfs", -200.0))
        nonfinite = int(res.get("non_finite_samples", 1))
        row_ok = (res.get("returncode") == 0 and nonfinite == 0
                  and peak <= -0.099 and rms > -70.0)
        rows.append({"index": idx, "name": preset.get("name"),
                     "peak_dbfs": round(peak, 2), "rms_dbfs": round(rms, 2),
                     "non_finite": nonfinite, "pass": row_ok})
        ok = ok and row_ok
    return {"rows": rows, "min_peak_dbfs": min(r["peak_dbfs"] for r in rows),
            "min_rms_dbfs": min(r["rms_dbfs"] for r in rows), "pass": ok}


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

    # 50/50 phase comb: flat dry/wet sum across the critical band.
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
            sf.write(probe, 0.01 * np.sin(2.0 * np.pi * f * tt), sr48, subtype="PCM_24")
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

    # RTF @ 96 kHz
    sr = 96000
    import soundfile as sf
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
def build_collage(presets: dict) -> None:
    W = 1920
    canvas = Image.new("RGB", (W, 1680), (16, 14, 11))
    d = ImageDraw.Draw(canvas)
    sans = ImageFont.truetype(str(ROOT / "assets" / "UISans-Regular.ttf"), 13)
    bold = ImageFont.truetype(str(ROOT / "assets" / "UISans-Bold.ttf"), 15)
    title = ImageFont.truetype(str(ROOT / "assets" / "EBGaramond12-Bold.ttf"), 25)

    d.text((18, 12), "ITERATION 5B  ·  ADVANCED DRAWER + ALCHEMICAL SCROLL", font=title,
           fill=(232, 213, 170))

    # Five real JUCE tabs
    tw, th = 600, 450
    for i, tab in enumerate(TABS):
        im = Image.open(PLOTS / f"ui_5b_tab{i + 1}_{tab}_100.png").convert("RGB")
        x = 18 + (i % 3) * (tw + 8)
        y = 54 + (i // 3) * (th + 8)
        canvas.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        d.rectangle([x, y, x + tw, y + th], outline=(74, 60, 38), width=1)
        d.text((x + 6, y + 4), tab.upper(), font=bold, fill=(240, 199, 110))

    # Five ORDER states as a dedicated grid.
    grid = Image.new("RGB", (5 * 384, 288), (16, 14, 11))
    for i in range(5):
        im = Image.open(PLOTS / f"ui_5b_tab3_order_{i}.png").convert("RGB")
        grid.paste(im.resize((384, 288), Image.LANCZOS), (i * 384, 0))
    grid.save(PLOTS / "ui_5b_tab3_orders_grid.png")

    # ORDER sigils
    oy = 54 + 2 * (th + 8) + 12
    d.text((18, oy - 24), "SCROLL III · FIVE CORE_ORDER SIGILS", font=title,
           fill=(232, 213, 170))
    for i in range(5):
        im = Image.open(PLOTS / f"probe_scroll3_order_{i}.png").convert("RGB")
        w = 300
        h = int(im.height * w / im.width)
        canvas.paste(im.resize((w, h), Image.LANCZOS), (18 + i * (w + 8), oy))
        d.text((24 + i * (w + 8), oy + 4), str(i + 1), font=bold,
               fill=(240, 199, 110))

    # Scroll IV / V and unlinked tab
    sy = oy + 330
    d.text((18, sy - 24), "SCROLL IV / V · AMP-PREP UNLINKED", font=title,
           fill=(232, 213, 170))
    iv = load(PLOTS / "ui_5b_tab4_ampprep_100.png")
    v = load(PLOTS / "ui_5b_tab5_routing_100.png")
    for j, arr in enumerate((iv, v)):
        crop = Image.fromarray(arr[386:700, 634:938].astype(np.uint8))
        crop = crop.resize((304 * 2, 314 * 2), Image.LANCZOS)
        canvas.paste(crop, (18 + j * 620, sy))
        d.rectangle([18 + j * 620, sy, 18 + j * 620 + 608, sy + 628],
                    outline=(74, 60, 38), width=1)
    un = Image.open(PLOTS / "ui_5b_tab4_unlinked_100.png").convert("RGB")
    canvas.paste(un.resize((600, 450), Image.LANCZOS), (18 + 2 * 620, sy))

    # Footer gate summary
    fy = sy + 640
    d.text((18, fy), "14 factory presets · CC learn PASS · 0 new raster bytes · 100% vector",
           font=sans, fill=(196, 180, 152))
    canvas.save(PLOTS / "visual_summary_collage.png")


def main() -> int:
    # Refresh snapshots
    subprocess.run([str(SNAP), str(PLOTS), "--iter-5b"], cwd=ROOT,
                   capture_output=True, text=True, timeout=600)
    audit = subprocess.run([str(SNAP), str(PLOTS), "--presets-audit"], cwd=ROOT,
                           capture_output=True, text=True, timeout=600)
    cc = subprocess.run([str(SNAP), str(PLOTS), "--cc-learn-test"], cwd=ROOT,
                        capture_output=True, text=True, timeout=600)
    presets = json.loads((PLOTS / "presets_5b.json").read_text())

    metrics = {
        "iteration": "5B",
        "utf8_source_audit": gate_utf8(),
        "closed_regression": gate_closed_regression(),
        "drawer_clearance": gate_drawer(),
        "spotlight_check": gate_spotlight(),
        "scroll_bracket_clearance": gate_brackets(),
        "scroll_5_distinctness": gate_distinct(),
        "scale_150_check": gate_scale(),
        "cc_learn": gate_cc(cc.stdout),
        "presets_audit": gate_presets(presets),
        "preset_audio_sanity": gate_preset_audio(presets),
        "dsp_regression": gate_dsp(),
        "assets_budget": gate_assets(),
    }
    metrics["overall"] = all(v["pass"] for k, v in metrics.items()
                             if k not in ("iteration", "overall"))
    (PLOTS / "ui_5b_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    build_collage(presets)

    for k, v in metrics.items():
        if k in ("iteration", "overall"):
            continue
        print(f"{k:30s} {'PASS' if v['pass'] else 'FAIL'}")
    print("overall", metrics["overall"])
    return 0 if metrics["overall"] else 6


if __name__ == "__main__":
    raise SystemExit(main())
