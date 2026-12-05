#!/usr/bin/env python3
"""Complex acceptance test for Glitch Knight Iteration 1B.

Runs: Null Test, Silence Sweep, Multi-SR x Multi-Block, Windows binary audit,
UI pixel audit, and builds the human visual collage. Strictly numeric (PIL/numpy).

Outputs:
  docs/reports/iter_1B_plots/validation_iter_1b.json
  docs/reports/iter_1B_plots/visual_summary_collage.png
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
TESTS = ROOT / "data" / "test_inputs"
TMP = ROOT / ".temp" / "validate_1b"
PLOTS = ROOT / "docs" / "reports" / "iter_1B_plots"
TMP.mkdir(parents=True, exist_ok=True)
PLOTS.mkdir(parents=True, exist_ok=True)

DI = ["di_chug_dropE.wav", "di_clean_arpeggio.wav",
      "di_lead_plus24.wav", "di_scrapes_dead.wav"]
SYNTH = ["probe_delta.wav", "probe_sine_110.wav", "probe_sine_440.wav",
         "probe_sine_7000.wav", "probe_sweep_20_20k.wav"]


def run_cli(name: str, inp: Path, extra: list[str] | None = None) -> dict:
    out = TMP / f"{name}.wav"
    metrics = TMP / f"{name}.json"
    cmd = [str(CLI), "--in", str(inp), "--out", str(out),
           "--json-metrics", str(metrics), "--block-size", "512"]
    if extra:
        cmd += extra
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not metrics.exists():
        return {"name": name, "pass": False, "error": proc.stderr.strip()[:500],
                "returncode": proc.returncode}
    data = json.loads(metrics.read_text())
    data["name"] = name
    data["pass"] = bool(data.get("null_test_pass")) and data.get("non_finite_samples", 1) == 0
    return data


def null_tests() -> list[dict]:
    results = []
    for f in DI + SYNTH:
        for engage in (1, 0):
            r = run_cli(f"null_{Path(f).stem}_e{engage}", TESTS / f,
                        ["--param", f"CORE_ENGAGE={engage}"])
            r["input"] = f
            r["engage"] = bool(engage)
            results.append(r)
    return results


def silence_sweeps() -> list[dict]:
    sweeps = ["CORE_WRATH=0:1", "CORE_DISCORD=0:1", "CORE_PURGE=0:1",
              "SYS_MIX=0:1", "ADV_TEMPORAL_FB=0:96", "ADV_COMB_FEEDBACK=0:98.5"]
    out = []
    for s in sweeps:
        ident = s.split("=")[0]
        r = run_cli(f"silence_{ident}", TESTS / "probe_silence_2s.wav", ["--sweep", s])
        r["sweep"] = s
        r["pass"] = (r.get("output_peak_dbfs", 0.0) < -120.0
                     and r.get("non_finite_samples", 1) == 0)
        out.append(r)
    return out


def multi_sr_block() -> list[dict]:
    out = []
    for sr in (44100, 48000, 96000):
        for bs in (16, 64, 512, 2048):
            name = f"msr_{sr}_{bs}"
            out_path = TMP / f"{name}.wav"
            metrics = TMP / f"{name}.json"
            cmd = [str(CLI), "--in", str(TESTS / "probe_sine_440.wav"),
                   "--out", str(out_path), "--json-metrics", str(metrics),
                   "--sr", str(sr), "--block-size", str(bs),
                   "--param", "CORE_ENGAGE=1"]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            rec = {"sr": sr, "block_size": bs, "returncode": proc.returncode}
            if proc.returncode == 0 and metrics.exists():
                d = json.loads(metrics.read_text())
                rec.update({"rtf": d["rtf"], "non_finite_samples": d["non_finite_samples"],
                            "max_abs_diff": d["max_abs_diff"]})
                rec["pass"] = (d["non_finite_samples"] == 0 and d["max_abs_diff"] == 0.0)
            else:
                rec["pass"] = False
                rec["error"] = proc.stderr.strip()[:300]
            out.append(rec)
    return out


def windows_binaries() -> dict:
    vst3 = next((ROOT / "build_win").rglob("*.vst3"), None)
    # find only the module file, not the bundle directory
    vst3 = next((p for p in (ROOT / "build_win").rglob("*.vst3") if p.is_file()), None)
    exe = next((p for p in (ROOT / "build_win").rglob("*.exe")), None)
    forbidden = ("libstdc++", "libgcc", "libwinpthread")

    def deps(path: Path) -> list[str]:
        out = subprocess.run(["x86_64-w64-mingw32-objdump", "-p", str(path)],
                             capture_output=True, text=True, check=True).stdout
        return sorted({line.split("DLL Name:", 1)[1].strip()
                       for line in out.splitlines() if "DLL Name:" in line})

    def exports(path: Path) -> list[str]:
        out = subprocess.run(["x86_64-w64-mingw32-objdump", "-p", str(path)],
                             capture_output=True, text=True, check=True).stdout
        return [s for s in ("GetPluginFactory", "InitDll", "ExitDll") if s in out]

    res = {"vst3": None, "standalone": None, "pass": False}
    if vst3:
        d = deps(vst3)
        e = exports(vst3)
        res["vst3"] = {"path": str(vst3.relative_to(ROOT)),
                       "bytes": vst3.stat().st_size,
                       "deps": d, "exports": e,
                       "forbidden_deps": [x for x in d if any(f in x.lower() for f in forbidden)],
                       "all_exports": all(x in e for x in ("GetPluginFactory", "InitDll", "ExitDll"))}
    if exe:
        d = deps(exe)
        res["standalone"] = {"path": str(exe.relative_to(ROOT)),
                             "bytes": exe.stat().st_size, "deps": d,
                             "forbidden_deps": [x for x in d if any(f in x.lower() for f in forbidden)]}
    if res["vst3"] and res["standalone"]:
        res["pass"] = (not res["vst3"]["forbidden_deps"]
                       and not res["standalone"]["forbidden_deps"]
                       and res["vst3"]["all_exports"])
    return res


def ui_pixel_audit() -> dict:
    expected = {"ui_skeleton_100.png": (640, 683),
                "ui_skeleton_125.png": (800, 854),
                "ui_skeleton_150.png": (960, 1024)}
    out = {"images": {}, "pass": True}
    for name, size in expected.items():
        p = PLOTS / name
        if not p.exists():
            out["pass"] = False
            out["images"][name] = {"exists": False}
            continue
        with Image.open(p) as im:
            a = np.asarray(im.convert("RGBA"))
        alpha = a[:, :, 3]
        h, w = alpha.shape
        central = a[int(h * 0.15):int(h * 0.85), int(w * 0.20):int(w * 0.80)]
        central_alpha = central[:, :, 3]
        rgb = a[:, :, :3].astype(np.float32)
        rec = {
            "exists": True,
            "size": [w, h],
            "size_ok": (w, h) == size,
            "mode": "RGBA",
            "unique_colors": int(len(np.unique(a.reshape(-1, 4), axis=0))),
            "alpha_coverage": round(float((alpha > 8).mean()), 5),
            "central_opaque_frac": round(float((central_alpha > 8).mean()), 5),
            "central_std": round(float(central[:, :, :3].std()), 3),
            "central_rgb_span": [int(central[:, :, c].min()) for c in range(3)]
                                + [int(central[:, :, c].max()) for c in range(3)],
            "aspect": round(w / h, 4),
        }
        # no fully transparent 64x64 hole inside the central body
        hole = False
        for y in range(0, max(1, central_alpha.shape[0] - 64), 32):
            for x in range(0, max(1, central_alpha.shape[1] - 64), 32):
                if central_alpha[y:y + 64, x:x + 64].mean() < 8:
                    hole = True
        rec["central_hole"] = hole
        rec["pass"] = (rec["size_ok"] and rec["unique_colors"] > 100
                       and rec["alpha_coverage"] > 0.3
                       and rec["central_opaque_frac"] > 0.95
                       and rec["central_std"] > 5.0 and not hole)
        out["pass"] = out["pass"] and rec["pass"]
        out["images"][name] = rec

    a = out["images"]
    if a.get("ui_skeleton_100.png", {}).get("size_ok") and a.get("ui_skeleton_150.png", {}).get("size_ok"):
        r1 = a["ui_skeleton_100.png"]["size"][0] / a["ui_skeleton_100.png"]["size"][1]
        r2 = a["ui_skeleton_150.png"]["size"][0] / a["ui_skeleton_150.png"]["size"][1]
        out["aspect_delta"] = round(abs(r1 - r2), 5)
    return out


def font(size: int):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def build_collage(summary: dict) -> Path:
    W = 1900
    left = Image.open(PLOTS / "ui_skeleton_100.png").convert("RGB")
    left.thumbnail((760, 900), Image.LANCZOS)
    right = Image.open(PLOTS / "reamp_proxy_check.png").convert("RGB")
    right.thumbnail((1080, 900), Image.LANCZOS)

    body_h = max(left.height, right.height)
    header_h, footer_h = 90, 210
    canvas = Image.new("RGB", (W, header_h + body_h + footer_h), (24, 24, 28))
    d = ImageDraw.Draw(canvas)
    d.text((24, 18), "GLITCH KNIGHT - ITERATION 1B VISUAL SUMMARY", font=font(28),
           fill=(232, 208, 150))
    d.text((24, 56), "UI skeleton + Amp-in-the-Loop proxy + numerical acceptance gates",
           font=font(15), fill=(190, 190, 200))
    canvas.paste(left, (24, header_h + (body_h - left.height) // 2))
    canvas.paste(right, (W - right.width - 24, header_h + (body_h - right.height) // 2))

    y = header_h + body_h + 16
    lines = [
        f"Null Test: {'PASS' if summary['null_test_pass'] else 'FAIL'}   "
        f"max|in-out| = {summary['null_max_diff']:.1f}",
        f"Silence Sweep: {'PASS' if summary['silence_pass'] else 'FAIL'}   "
        f"peak = {summary['silence_peak_dbfs']:.1f} dBFS",
        f"Multi-SR x Block: {'PASS' if summary['multi_sr_pass'] else 'FAIL'}   "
        f"max RTF = {summary['max_rtf']:.5f}",
        f"Windows binaries: {'PASS' if summary['windows_pass'] else 'FAIL'}   "
        f"VST3 = {summary['vst3_mb']:.2f} MB   EXE = {summary['exe_mb']:.2f} MB",
        f"UI Pixel Audit: {'PASS' if summary['ui_pass'] else 'FAIL'}   "
        f"sizes 640x683 / 800x854 / 960x1024",
    ]
    for line in lines:
        d.text((28, y), line, font=font(17), fill=(210, 215, 225))
        y += 30
    path = PLOTS / "visual_summary_collage.png"
    canvas.save(path)
    return path


def main() -> None:
    print("[validate] null tests")
    nulls = null_tests()
    null_pass = all(r.get("pass") for r in nulls)
    null_max = max((r.get("max_abs_diff", 0.0) for r in nulls), default=0.0)

    print("[validate] silence sweeps")
    sil = silence_sweeps()
    sil_pass = all(r.get("pass") for r in sil)
    sil_peak = max((r.get("output_peak_dbfs", 0.0) for r in sil), default=0.0)

    print("[validate] multi-SR x multi-block")
    msr = multi_sr_block()
    msr_pass = all(r.get("pass") for r in msr)
    max_rtf = max((r.get("rtf", 0.0) for r in msr), default=0.0)

    print("[validate] windows binaries")
    win = windows_binaries()

    print("[validate] UI pixel audit")
    ui = ui_pixel_audit()

    summary = {
        "iteration": "1B",
        "null_test_pass": null_pass,
        "null_max_diff": null_max,
        "null_tests": nulls,
        "silence_pass": sil_pass,
        "silence_peak_dbfs": sil_peak,
        "silence_sweeps": sil,
        "multi_sr_pass": msr_pass,
        "max_rtf": max_rtf,
        "multi_sr_block": msr,
        "windows_pass": win.get("pass", False),
        "vst3_mb": (win["vst3"]["bytes"] / 1048576) if win.get("vst3") else 0.0,
        "exe_mb": (win["standalone"]["bytes"] / 1048576) if win.get("standalone") else 0.0,
        "windows": win,
        "ui_pass": ui.get("pass", False),
        "ui": ui,
    }
    summary["overall_pass"] = bool(null_pass and sil_pass and msr_pass
                                   and summary["windows_pass"] and summary["ui_pass"])

    path = PLOTS / "validation_iter_1b.json"
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    collage = build_collage(summary)

    print(json.dumps({
        "overall_pass": summary["overall_pass"],
        "null": summary["null_test_pass"],
        "silence": summary["silence_pass"],
        "multi_sr": summary["multi_sr_pass"],
        "windows": summary["windows_pass"],
        "ui": summary["ui_pass"],
        "json": str(path),
        "collage": str(collage),
    }, indent=2))
    raise SystemExit(0 if summary["overall_pass"] else 1)


if __name__ == "__main__":
    main()
