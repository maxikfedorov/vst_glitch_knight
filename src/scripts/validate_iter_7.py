#!/usr/bin/env python3
"""Iteration 7 — bohemian scroll miniatures, branding refresh and v1.1.0 QA.

All checks are numeric (Pillow / NumPy / struct); no image is ever inspected
visually. The script also assembles the reviewer collage.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
PLOTS = ROOT / "docs" / "reports" / "iter_7_plots"
TMP = ROOT / ".temp" / "iter_7"
IMAGES = ROOT / "docs" / "images"
ASSETS = ROOT / "assets"
DIST = ROOT / "dist"
SNAP = ROOT / "build_linux/gk_ui_snapshot_artefacts/Release/gk_ui_snapshot"
WIN = ROOT / "build_win" / "GlitchKnight_artefacts" / "Release"
VST_BIN = WIN / "VST3" / "Glitch Knight.vst3" / "Contents" / "x86_64-win" / "Glitch Knight.vst3"
EXE_BIN = WIN / "Standalone" / "Glitch Knight.exe"
DEPLOYED = Path("/mnt/c/Program Files/Common Files/VST3/GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3")

sys.path.insert(0, str(ROOT / "src" / "scripts"))
import validate_iter_6a as V  # noqa: E402

SCROLL_STATES = [
    ("scroll_1_input_brain", "ui_7_tab1_input_100.png", False),
    ("scroll_2_temporal_siege", "ui_7_tab2_temporal_100.png", False),
    ("scroll_3_order1_scream", "ui_7_tab3_order0_100.png", True),
    ("scroll_3_order2_cyber", "ui_7_tab3_order1_100.png", True),
    ("scroll_3_order3_shard", "ui_7_tab3_order2_100.png", True),
    ("scroll_3_order4_forge", "ui_7_tab3_order3_100.png", True),
    ("scroll_3_order5_veil", "ui_7_tab3_order4_100.png", True),
    ("scroll_4_ampprep_purge", "ui_7_tab4_ampprep_100.png", False),
    ("scroll_5_routing_midi", "ui_7_tab5_routing_100.png", False),
]


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


def luma(rgb: np.ndarray) -> np.ndarray:
    return rgb[:, :, 0] * 0.2126 + rgb[:, :, 1] * 0.7152 + rgb[:, :, 2] * 0.0722


def gate_scroll_assets() -> dict:
    p = ROOT / "docs/reports/iter_7_scroll_assets.json"
    if not p.exists():
        return {"pass": False, "error": "missing scroll asset report"}
    d = json.loads(p.read_text())
    rows = d.get("scrolls", [])
    ok = (len(rows) == 9 and d.get("distinct")
          and not d.get("failures")
          and all(r.get("target_size") == [512, 512] and r.get("pass") for r in rows)
          and d.get("assets_total_bytes", 10**12) <= int(4.2 * 1024 * 1024))
    return {"count": len(rows), "distinct": d.get("distinct"),
            "assets_mb": d.get("assets_total_mb"),
            "vignetted": sum(1 for r in rows if r.get("vignette_applied")),
            "rows": [{"slot": r["slot"], "bytes": r["bytes"],
                      "md5": r["target_md5"], "edge": r["edge_mean_after"]}
                     for r in rows],
            "pass": bool(ok)}


def gate_scroll_ui() -> dict:
    rows, panel_hashes = [], []
    page_crops = []
    ok = True
    for slot, name, mutator in SCROLL_STATES:
        p = PLOTS / name
        if not p.exists():
            rows.append({"slot": slot, "pass": False, "error": "missing render"})
            ok = False
            continue
        rgb = load(p)
        panel = rgb[386:700, 634:938]
        g = luma(panel)
        side = 224 if mutator else 252
        left = 40 if mutator else 26
        top = 80 if mutator else 50
        crop = g[top:top + side, left:left + side]
        page_crops.append(crop)

        rgb_crop = panel[top:top + side, left:left + side]
        panel_hashes.append(hashlib.md5(rgb_crop.astype(np.uint8).tobytes()).hexdigest())

        header = g[0:47, 24:280]
        ink = header > np.median(header) + 18.0
        ys, xs = np.nonzero(ink)
        header_bottom = int(ys.max()) if ys.size else -1
        header_left = int(xs.min()) + 24 if xs.size else 99
        header_gap = top - header_bottom - 1

        pill_bottom, pill_gap = -1, 99
        if mutator:
            pills = g[47:78, 10:294]
            pi = pills > np.median(pills) + 18.0
            py, _ = np.nonzero(pi)
            pill_bottom = int(py.max()) + 47 if py.size else -1
            pill_gap = top - pill_bottom - 1

        row_ok = bool(crop.shape == (side, side) and crop.std() > 25.0
                      and ys.size > 40 and header_gap >= 4
                      and header_left >= 24
                      and (not mutator or pill_gap >= 7))
        rows.append({"slot": slot, "shape": list(crop.shape),
                     "std": round(float(crop.std()), 2),
                     "header_gap": header_gap, "header_left": header_left,
                     "pill_gap": pill_gap, "pass": row_ok})
        ok = ok and row_ok

    distinct = len(set(panel_hashes)) == len(panel_hashes)
    min_pair_diff = 999.0
    for i in range(len(page_crops)):
        for j in range(i + 1, len(page_crops)):
            if page_crops[i].shape == page_crops[j].shape:
                d = float(np.abs(page_crops[i] - page_crops[j]).mean())
                min_pair_diff = min(min_pair_diff, d)
    ok = ok and distinct and min_pair_diff > 4.0
    return {"rows": rows, "distinct": distinct,
            "min_pair_diff": round(min_pair_diff, 3), "pass": bool(ok)}


def gate_brand_media() -> dict:
    ico = ROOT / "installer/assets/glitch_knight.ico"
    b = ico.read_bytes()
    _, typ, count = struct.unpack("<HHH", b[:6])
    sizes, bpps = [], []
    for i in range(count):
        w, h, _cc, _r, _pl, bc, _size, _off = struct.unpack(
            "<BBBBHHII", b[6 + 16 * i:22 + 16 * i])
        sizes.append(w or 256)
        bpps.append(bc)
    old = subprocess.run(["git", "show", "v1.0.0:installer/assets/glitch_knight.ico"],
                         cwd=ROOT, capture_output=True).stdout
    old_md5 = hashlib.md5(old).hexdigest() if old else None

    crest = Image.open(IMAGES / "brand_crest.png")
    crest_a = np.asarray(crest.convert("RGBA")).astype(np.float32)
    corners = [float(crest_a[y, x, :3].mean()) for y, x in
               [(0, 0), (0, -1), (-1, 0), (-1, -1)]]

    bmp = (ROOT / "installer/assets/nsis_header.bmp").read_bytes()
    dib_size, bw, bh, planes, bpp, compression = struct.unpack("<IiiHHI", bmp[14:34])
    row = ((bw * bpp + 31) // 32) * 4
    expected_bmp = 14 + dib_size + row * abs(bh)

    media = json.loads((ROOT / "docs/reports/media_M2_assets.json").read_text())
    by_slot = {a["slot"]: a for a in media["assets"]}
    v2 = {s: (by_slot.get(s, {}).get("source", ""),
              by_slot.get(s, {}).get("source_md5"))
          for s in ("app_icon_src", "brand_crest", "nsis_header_src")}
    v2_ok = all("_v2." in src and mdigest for src, mdigest in v2.values())

    checks = {
        "ico_layers": count == 7 and sizes == [16, 24, 32, 48, 64, 128, 256],
        "ico_32bpp": all(x == 32 for x in bpps),
        "ico_type": typ == 1,
        "ico_new_md5": old_md5 is not None and md5(ico) != old_md5,
        "crest_size": crest.size == (512, 512),
        "crest_rgba": crest.mode == "RGBA",
        "crest_dark_corners": max(corners) < 60.0,
        "bmp_geometry": (bw, bh, bpp, compression) == (150, 57, 24, 0),
        "bmp_bytes": len(bmp) == expected_bmp,
        "v2_sources": v2_ok,
    }
    return {"checks": checks, "ico_md5": md5(ico), "ico_old_md5": old_md5,
            "crest_corners": [round(c, 1) for c in corners],
            "v2_sources": v2, "pass": all(checks.values())}


def gate_release_version() -> dict:
    cmake = (ROOT / "CMakeLists.txt").read_text()
    about = (ROOT / "src/ui/about_overlay.cpp").read_text()
    project = re.search(r"project\(GlitchKnight VERSION ([0-9.]+)", cmake)
    plugin = re.search(r"juce_add_plugin\(GlitchKnight.*?VERSION ([0-9.]+)", cmake, re.S)
    return {"project": project.group(1) if project else None,
            "plugin": plugin.group(1) if plugin else None,
            "about": "v1.1.0" in about and "v1.0.0" not in about,
            "pass": bool(project and plugin and project.group(1) == "1.1.0"
                         and plugin.group(1) == "1.1.0"
                         and "v1.1.0" in about and "v1.0.0" not in about)}


def gate_scroll_source() -> dict:
    layout = json.loads((ASSETS / "advanced_layout.json").read_text())
    titles = [t["scroll_title"] for t in layout["tabs"]]
    expected = ["SCROLL I · VOX PRIMA", "SCROLL II · FILUM TEMPORIS",
                "SCROLL III · SIGILLUM", "SCROLL IV · CLYPEUS",
                "SCROLL V · ROSA VIARUM"]
    src = (ROOT / "src/ui/alchemical_scroll.cpp").read_text()
    header = (ROOT / "src/ui/alchemical_scroll.h").read_text()
    checks = {
        "titles": titles == expected,
        "nine_images": all(f"scroll_{i}_" in src for i in (1, 2, 3, 4, 5))
                        and src.count("BinaryData::scroll_") >= 9,
        "cached_not_paint": "loadImages();" in src and "std::array<juce::Image, 9>" in header,
        "no_30hz_timer": "startTimerHz" not in src and "timerCallback" not in header,
        "order_guard": "if (order != lastOrder)" in src,
        "pill_click": "CORE_ORDER" in src and "setValueNotifyingHost" in src,
        "square_frames": "kPageSideNormal = 252.0f" in src
                         and "kPageSideMutator = 224.0f" in src,
    }
    return {"titles": titles, "checks": checks, "pass": all(checks.values())}


def gate_readme() -> dict:
    text = (ROOT / "README.md").read_text()
    targets = re.findall(r'<img[^>]+src="([^"]+)"', text)
    targets += re.findall(r'!\[[^\]]*\]\(([^)]+)\)', text)
    targets += re.findall(r"(?<!!)\[[^\]]+\]\(([^)]+)\)", text)
    bad, checked = [], set()
    for t in targets:
        t = t.split("#", 1)[0].strip()
        if not t or t.startswith(("http://", "https://", "mailto:", "#")):
            continue
        if t in checked:
            continue
        checked.add(t)
        if not (ROOT / t).exists():
            bad.append(t)
    stale = ["status-v1.0.0", "v1.0.0 RELEASED", "in development"]
    hits = [s for s in stale if s in text]
    required = ["v1.1.0", "nine bohemian", "ui_front_panel.webp",
                "ui_advanced_mutator.webp", "ui_advanced_ampprep.webp"]
    missing = [s for s in required if s.lower() not in text.lower()]
    return {"links": len(checked), "missing": bad, "stale": hits,
            "required_missing": missing,
            "pass": bool(not bad and not hits and not missing)}


def gate_webp() -> dict:
    rows, ok = [], True
    for name in ("ui_front_panel.webp", "ui_advanced_mutator.webp",
                 "ui_advanced_ampprep.webp"):
        p = IMAGES / name
        if not p.exists():
            rows.append({"file": name, "pass": False})
            ok = False
            continue
        im = Image.open(p)
        good = (im.mode == "RGB" and im.format == "WEBP"
                and im.size == (1440, 1080) and p.stat().st_size < 350 * 1024)
        rows.append({"file": name, "mode": im.mode, "size": list(im.size),
                     "bytes": p.stat().st_size, "pass": good})
        ok = ok and good
    return {"rows": rows, "pass": ok}


def gate_assets() -> dict:
    files = [p for p in ASSETS.rglob("*") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    rasters = [p for p in files if p.suffix.lower() in
               (".png", ".jpg", ".jpeg", ".webp", ".bmp")]
    scrolls = sorted(ASSETS.glob("scroll_*.jpg"))
    return {"bytes": total, "mb": round(total / 1024 / 1024, 3),
            "raster_count": len(rasters), "scrolls": len(scrolls),
            "pass": bool(total <= int(4.2 * 1024 * 1024)
                         and len(rasters) == 23 and len(scrolls) == 9)}


def gate_windows_binary() -> dict:
    if not VST_BIN.exists() or not EXE_BIN.exists():
        return {"pass": False, "error": "release binaries missing"}
    objdump = subprocess.run(["x86_64-w64-mingw32-objdump", "-p", str(VST_BIN)],
                             capture_output=True, text=True).stdout
    dlls = re.findall(r"DLL Name:\s*(\S+)", objdump)
    mingw = [d for d in dlls if re.search(r"libstdc|libgcc|libwinpthread", d, re.I)]
    exports = len(re.findall(r"GetPluginFactory|InitDll|ExitDll", objdump))
    headers = subprocess.run(["x86_64-w64-mingw32-objdump", "-h", str(EXE_BIN)],
                             capture_output=True, text=True).stdout
    return {"vst_bytes": VST_BIN.stat().st_size, "exe_bytes": EXE_BIN.stat().st_size,
            "mingw_dlls": mingw, "exports": exports,
            "icon_resource": ".rsrc" in headers, "vst_md5": md5(VST_BIN),
            "pass": bool(not mingw and exports >= 3 and ".rsrc" in headers)}


def gate_deployed() -> dict:
    same = DEPLOYED.exists() and md5(DEPLOYED) == md5(VST_BIN)
    return {"deployed": DEPLOYED.exists(),
            "md5": md5(DEPLOYED) if DEPLOYED.exists() else None,
            "source_md5": md5(VST_BIN) if VST_BIN.exists() else None,
            "pass": bool(same)}


def gate_artifacts() -> dict:
    setup = DIST / "GlitchKnight_v1.1.0_Windows_x64_Setup.exe"
    portable = DIST / "GlitchKnight_v1.1.0_Windows_x64_Portable.zip"
    sums = DIST / "SHA256SUMS.txt"
    checksums_ok = False
    if sums.exists():
        checksums_ok = True
        for line in sums.read_text().splitlines():
            if not line.strip():
                continue
            digest, name = line.split()
            f = DIST / name
            if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != digest:
                checksums_ok = False
    entries, zip_ok = [], False
    if portable.exists():
        with zipfile.ZipFile(portable) as z:
            entries = z.namelist()
            zip_ok = all(x in entries for x in
                         ("GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3",
                          "Glitch Knight.exe", "LICENSE", "INSTALL_PORTABLE.txt"))
    return {"setup": setup.exists(), "portable": portable.exists(),
            "setup_bytes": setup.stat().st_size if setup.exists() else 0,
            "portable_bytes": portable.stat().st_size if portable.exists() else 0,
            "checksums_ok": checksums_ok, "zip_ok": zip_ok,
            "pass": bool(setup.exists() and portable.exists()
                         and checksums_ok and zip_ok
                         and setup.stat().st_size > 1_000_000)}


def regression() -> dict:
    compat = TMP / "iter_6a_compat"
    subprocess.run([str(SNAP), str(compat), "--iter-6a"], cwd=ROOT,
                   capture_output=True, timeout=900)
    V.PLOTS = compat
    subprocess.run([str(SNAP), str(PLOTS), "--presets-audit"], cwd=ROOT,
                   capture_output=True, timeout=600)
    presets = json.loads((PLOTS / "presets_7.json").read_text())
    cc = subprocess.run([str(SNAP), str(TMP), "--cc-learn-test"], cwd=ROOT,
                        capture_output=True, text=True, timeout=600)
    return {
        "utf8_source_audit": V.gate_utf8(),
        "padding_air_audit": V.gate_air(),
        "legibility_audit": V.gate_legibility(),
        "order_discrete_snap": V.gate_order(),
        "cc_learn": V.gate_cc(cc.stdout),
        "undo_transactions": V.gate_undo(),
        "presets_audit": V.gate_presets(presets),
        "preset_audio_sanity": V.gate_preset_audio(presets),
        "fast_tanh": V.gate_fast_tanh(),
        "hibernation": V.gate_hibernation(),
        "dsp_smoke": V.gate_dsp_smoke(),
        "multi_sr_block_fuzz": V.gate_fuzz(),
        "cpu_benchmark": V.gate_cpu(),
        "dead_control_3c": V.gate_3c(),
    }


def build_collage() -> None:
    PLOTS.mkdir(parents=True, exist_ok=True)
    title = ImageFont.truetype(str(ASSETS / "EBGaramond12-Bold.ttf"), 30)
    label = ImageFont.truetype(str(ASSETS / "UISans-Bold.ttf"), 16)
    small = ImageFont.truetype(str(ASSETS / "UISans-Regular.ttf"), 13)
    W, H = 1920, 1620
    c = Image.new("RGB", (W, H), (16, 14, 11))
    d = ImageDraw.Draw(c)
    d.text((24, 14), "GLITCH KNIGHT v1.1.0 — BOHEMIAN SCROLL MINIATURES", font=title,
           fill=(232, 213, 170))
    d.text((24, 52), "Nine live JUCE states (5 tabs + 5 Orders) at 512x512 source",
           font=small, fill=(154, 140, 116))

    for i, (slot, name, mutator) in enumerate(SCROLL_STATES):
        a = load(PLOTS / name)
        panel = a[386:700, 634:938]
        side = 224 if mutator else 252
        left = 40 if mutator else 26
        top = 80 if mutator else 50
        crop = Image.fromarray(panel[top:top + side, left:left + side].astype(np.uint8))
        crop = crop.resize((180, 180), Image.LANCZOS)
        x = 24 + (i % 3) * 190
        y = 92 + (i // 3) * 212
        c.paste(crop, (x, y))
        d.rectangle([x - 1, y - 1, x + 180, y + 180], outline=(201, 162, 75))
        d.text((x, y + 184), slot.replace("scroll_", "").replace("_", " "), font=small,
               fill=(216, 199, 164))

    # Full 150 % tabs.
    tabs = [("ui_7_tab1_input_150.png", "TAB I · INPUT & BRAIN"),
            ("ui_7_tab3_scream_150.png", "TAB III · MUTATOR · SCREAM"),
            ("ui_7_tab4_ampprep_150.png", "TAB IV · AMP-PREP")]
    pw, ph = 640, 480
    for i, (name, cap) in enumerate(tabs):
        im = Image.open(PLOTS / name).convert("RGB").resize((pw, ph), Image.LANCZOS)
        x, y = 620, 92 + i * 512
        c.paste(im, (x, y))
        d.rectangle([x - 1, y - 1, x + pw, y + ph], outline=(201, 162, 75))
        d.text((x, y + ph + 6), cap, font=label, fill=(232, 213, 170))

    # Branding crops.
    icon = Image.open(IMAGES / "app_icon_256.png").convert("RGB").resize((120, 120), Image.LANCZOS)
    crest = Image.open(IMAGES / "brand_crest.png").convert("RGB").resize((150, 150), Image.LANCZOS)
    header = Image.open(ROOT / "installer/assets/nsis_header.bmp").convert("RGB").resize((300, 114), Image.LANCZOS)
    c.paste(icon, (24, 730)); c.paste(crest, (170, 715)); c.paste(header, (340, 733))
    d.text((24, 860), "NEW BRANDING · icon / crest / NSIS header", font=label,
           fill=(232, 213, 170))
    d.text((24, 884), "icon 7 layers 16..256 · crest 512 RGBA · header 150x57 24-bit",
           font=small, fill=(154, 140, 116))
    d.text((24, 1580), "docs/reports/iter_7_plots · JUCE renders + numeric audits",
           font=small, fill=(120, 108, 88))
    c.save(PLOTS / "visual_summary_collage.png")


def main() -> int:
    PLOTS.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    if not (PLOTS / "ui_7_tab3_order4_100.png").exists():
        subprocess.run([str(SNAP), str(PLOTS), "--iter-7"], cwd=ROOT,
                       capture_output=True, timeout=900)
    if not (PLOTS / "presets_7.json").exists():
        subprocess.run([str(SNAP), str(PLOTS), "--presets-audit"], cwd=ROOT,
                       capture_output=True, timeout=600)

    gates = {
        "scroll_asset_pipeline": gate_scroll_assets(),
        "scroll_ui_9_distinct": gate_scroll_ui(),
        "scroll_source_audit": gate_scroll_source(),
        "brand_media_audit": gate_brand_media(),
        "release_version": gate_release_version(),
        "readme_release": gate_readme(),
        "webp_showcase": gate_webp(),
        "assets_budget": gate_assets(),
        "windows_binary": gate_windows_binary(),
        "deployed_build": gate_deployed(),
        "release_artifacts": gate_artifacts(),
    }
    gates.update(regression())
    overall = all(bool(g.get("pass")) for g in gates.values())
    (PLOTS / "validation_iter_7.json").write_text(
        json.dumps({"iteration": "7", "gates": gates, "overall": overall},
                   indent=2, ensure_ascii=False) + "\n")
    build_collage()

    for name, g in gates.items():
        print(f"{name:<26} {'PASS' if g.get('pass') else 'FAIL'}")
    print("overall", overall)
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
