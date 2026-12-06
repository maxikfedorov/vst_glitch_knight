#!/usr/bin/env python3
"""Iteration 6B — release packaging validation (numeric, no vision).

Gates:
  1. release_version      — 1.0.0 in CMake / plugin target / About overlay
  2. about_snapshot       — 960x720 About render with visible version ink
  3. readme_links         — every relative README link exists
  4. readme_status        — no stale pre-release wording
  5. webp_showcase        — 3 TrueColor RGB 1440x1080 WebP < 350 KB each
  6. nsis_audit           — MUI2/x64/admin, VST3 bundle, ARP keys, uninstaller
  7. release_artifacts    — Setup.exe + Portable.zip + valid SHA256SUMS
  8. gitignore_audit      — release/build dirs untracked
  9. windows_binary       — static MinGW build, exports, icon resource
 10. deployed_build       — installed VST3 MD5 matches the release artefact
 11. regression           — Null/Silence/Phase, hibernation, fuzz, 3C,
                            presets, UTF-8, assets budget
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PLOTS = ROOT / "docs" / "reports" / "iter_6B_plots"
IMAGES = ROOT / "docs" / "images"
DIST = ROOT / "dist"
WIN = ROOT / "build_win" / "GlitchKnight_artefacts" / "Release"
VST_BIN = WIN / "VST3" / "Glitch Knight.vst3" / "Contents" / "x86_64-win" / "Glitch Knight.vst3"
EXE_BIN = WIN / "Standalone" / "Glitch Knight.exe"
DEPLOYED = Path("/mnt/c/Program Files/Common Files/VST3/GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3")

sys.path.insert(0, str(ROOT / "src" / "scripts"))
import validate_iter_6a as V  # noqa: E402


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gate_release_version() -> dict:
    cmake = (ROOT / "CMakeLists.txt").read_text()
    about = (ROOT / "src/ui/about_overlay.cpp").read_text()
    project = re.search(r"project\(GlitchKnight VERSION ([0-9.]+)", cmake)
    plugin = re.search(r"juce_add_plugin\(GlitchKnight.*?VERSION ([0-9.]+)", cmake, re.S)
    rows = {
        "cmake_project": project.group(1) if project else None,
        "plugin_target": plugin.group(1) if plugin else None,
        "about_overlay": "v1.0.0" in about,
        "stale_about": "v0.4.5" in about,
    }
    return {**rows, "pass": bool(rows["cmake_project"] == "1.0.0"
                                 and rows["plugin_target"] == "1.0.0"
                                 and rows["about_overlay"]
                                 and not rows["stale_about"])}


def gate_about_snapshot() -> dict:
    p = PLOTS / "ui_6b_about_100.png"
    if not p.exists():
        return {"pass": False, "error": "missing snapshot"}
    im = np.asarray(Image.open(p).convert("L")).astype(float)
    # Version subtitle band inside the card (see AboutOverlay geometry).
    band = im[330:356, 186:774]
    background = float(np.median(band))
    ink = int(np.count_nonzero(np.abs(band - background) > 22.0))
    return {"size": list(Image.open(p).size), "ink_pixels": ink,
            "pass": bool(Image.open(p).size == (960, 720) and ink > 120)}


def gate_showcase_states() -> dict:
    front = np.asarray(Image.open(PLOTS / "ui_6b_front_150.png")
                       .convert("RGB")).astype(float)
    mut = np.asarray(Image.open(PLOTS / "ui_6b_mutator_150.png")
                     .convert("RGB")).astype(float)
    amp = np.asarray(Image.open(PLOTS / "ui_6b_ampprep_150.png")
                     .convert("RGB")).astype(float)
    # ENGAGE LED at design (326.7, 547.2) -> 150 % (490, 821).
    led = front[810:834, 478:502].reshape(-1, 3).mean(axis=0)
    amber = float(led[0] - led[1]) >= 20.0 and float(led[0]) > 150.0
    drawer = float(np.abs(front[600:, :] - mut[600:, :]).mean())
    tabs = float(np.abs(mut[300:900, 300:] - amp[300:900, 300:]).mean())
    return {"engage_led_rgb": [round(float(v), 1) for v in led],
            "engage_amber": amber, "drawer_delta": round(drawer, 2),
            "tab_delta": round(tabs, 2),
            "pass": bool(amber and drawer > 40.0 and tabs > 2.0)}


def gate_readme_links() -> dict:
    text = (ROOT / "README.md").read_text()
    targets = re.findall(r'<img[^>]+src="([^"]+)"', text)
    targets += re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)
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
    return {"count": len(checked), "missing": bad, "pass": not bad}


def gate_readme_status() -> dict:
    text = (ROOT / "README.md").read_text()
    stale = ["in development toward v1.0.0", "Stage 2 in development",
             "screenshots coming", "Coming with v1.0.0",
             "SLOT: Real Plugin UI", "Artifacts appear when v1.0.0 ships",
             "IN DEVELOPMENT TOWARD"]
    hits = [s for s in stale if s.lower() in text.lower()]
    required = ["v1.0.0", "released", "ui_front_panel.webp",
                "ui_advanced_mutator.webp", "ui_advanced_ampprep.webp",
                "53", "14", "Zero-Idle"]
    missing = [s for s in required if s.lower() not in text.lower()]
    return {"stale": hits, "missing": missing, "pass": not hits and not missing}


def gate_webp() -> dict:
    rows, ok = [], True
    for name in ("ui_front_panel.webp", "ui_advanced_mutator.webp",
                 "ui_advanced_ampprep.webp"):
        p = IMAGES / name
        good = False
        row = {"file": name, "exists": p.exists()}
        if p.exists():
            im = Image.open(p)
            size = p.stat().st_size
            row.update({"mode": im.mode, "format": im.format,
                        "size": list(im.size), "bytes": size})
            good = (im.mode == "RGB" and im.format == "WEBP"
                    and im.size == (1440, 1080) and size < 350 * 1024)
        row["pass"] = good
        ok = ok and good
        rows.append(row)
    return {"rows": rows, "pass": ok}


def gate_nsis() -> dict:
    text = (ROOT / "installer/glitch_knight_installer.nsi").read_text()
    checks = {
        "mui2": '!include "MUI2.nsh"' in text,
        "x64_reg": "SetRegView 64" in text,
        "admin": "RequestExecutionLevel admin" in text,
        "vst3_dir": r"$PROGRAMFILES64\Common Files\VST3\GlitchKnight.vst3" in text,
        "bundle_recursive": 'File /r "${SRC_VST3}' in text,
        "preclean": 'RMDir /r "${VST3_DIR}"' in text,
        "arp_version": 'WriteRegStr HKLM "${REG_UNINSTALL}" "DisplayVersion"' in text,
        "arp_publisher": 'WriteRegStr HKLM "${REG_UNINSTALL}" "Publisher"' in text,
        "estimated_size": "EstimatedSize" in text,
        "uninstall_vst3": 'RMDir /r "${VST3_DIR}"' in text.split('Section "Uninstall"')[-1],
        "no_pdf_manual": "Codex_Manual.pdf" not in text,
        "license_page": '!insertmacro MUI_PAGE_LICENSE "../LICENSE"' in text,
    }
    return {**checks, "pass": all(checks.values())}


def gate_artifacts() -> dict:
    setup = DIST / "GlitchKnight_v1.0.0_Windows_x64_Setup.exe"
    portable = DIST / "GlitchKnight_v1.0.0_Windows_x64_Portable.zip"
    sums = DIST / "SHA256SUMS.txt"
    rows = {"setup": setup.exists(), "portable": portable.exists(),
            "sums": sums.exists()}
    entries = []
    checksums_ok = False
    zip_ok = False
    if sums.exists():
        checksums_ok = True
        for line in sums.read_text().splitlines():
            if not line.strip():
                continue
            digest, name = line.split()
            f = DIST / name
            if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != digest:
                checksums_ok = False
    if portable.exists():
        with zipfile.ZipFile(portable) as z:
            entries = sorted(z.namelist())
            required = ["GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3",
                        "Glitch Knight.exe", "LICENSE", "INSTALL_PORTABLE.txt"]
            zip_ok = all(r in entries for r in required)
    rows.update({
        "setup_bytes": setup.stat().st_size if setup.exists() else 0,
        "portable_bytes": portable.stat().st_size if portable.exists() else 0,
        "portable_entries": entries,
        "checksums_ok": checksums_ok,
        "zip_ok": zip_ok,
    })
    rows["pass"] = bool(all(v for k, v in rows.items()
                            if k in ("setup", "portable", "sums"))
                        and checksums_ok and zip_ok
                        and rows["setup_bytes"] > 1_000_000)
    return rows


def gate_gitignore() -> dict:
    ignore = (ROOT / ".gitignore").read_text()
    patterns = ["build_linux/", "build_win/", "dist/", ".venv/", ".temp/",
                "user/media/", "data/iter_*/", "external/JUCE/"]
    missing = [p for p in patterns if p not in ignore]
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                             text=True).stdout.splitlines()
    leaks = [f for f in tracked if f.startswith(
        ("build_win/", "build_linux/", "dist/", ".temp/", ".venv/", "user/media/"))]
    return {"missing_patterns": missing, "tracked_leaks": leaks[:20],
            "pass": not missing and not leaks}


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
    icon = ".rsrc" in headers
    return {"vst_bytes": VST_BIN.stat().st_size, "exe_bytes": EXE_BIN.stat().st_size,
            "mingw_dlls": mingw, "exports": exports, "icon_resource": icon,
            "vst_md5": md5(VST_BIN),
            "pass": bool(not mingw and exports >= 3 and icon)}


def gate_deployed() -> dict:
    exists = DEPLOYED.exists()
    same = exists and md5(DEPLOYED) == md5(VST_BIN)
    return {"deployed": exists, "md5": md5(DEPLOYED) if exists else None,
            "source_md5": md5(VST_BIN) if VST_BIN.exists() else None,
            "pass": bool(same)}


def regression() -> dict:
    snap = ROOT / "build_linux/gk_ui_snapshot_artefacts/Release/gk_ui_snapshot"
    subprocess.run([str(snap), str(PLOTS), "--presets-audit"], cwd=ROOT,
                   capture_output=True)
    presets_path = PLOTS / "presets_6b.json"
    presets = json.loads(presets_path.read_text()) if presets_path.exists() else {}
    return {
        "utf8_source_audit": V.gate_utf8(),
        "presets_audit": V.gate_presets(presets),
        "preset_audio_sanity": V.gate_preset_audio(presets),
        "fast_tanh": V.gate_fast_tanh(),
        "hibernation": V.gate_hibernation(),
        "dsp_smoke": V.gate_dsp_smoke(),
        "multi_sr_block_fuzz": V.gate_fuzz(),
        "cpu_benchmark": V.gate_cpu(),
        "dead_control_3c": V.gate_3c(),
        "assets_budget": V.gate_assets(),
    }


def main() -> int:
    PLOTS.mkdir(parents=True, exist_ok=True)
    if not (PLOTS / "presets_6b.json").exists():
        snap = ROOT / "build_linux/gk_ui_snapshot_artefacts/Release/gk_ui_snapshot"
        subprocess.run([str(snap), str(PLOTS), "--presets-audit"], cwd=ROOT,
                       capture_output=True)

    gates = {
        "release_version": gate_release_version(),
        "about_snapshot": gate_about_snapshot(),
        "readme_links": gate_readme_links(),
        "readme_status": gate_readme_status(),
        "webp_showcase": gate_webp(),
        "showcase_states": gate_showcase_states(),
        "nsis_audit": gate_nsis(),
        "release_artifacts": gate_artifacts(),
        "gitignore_audit": gate_gitignore(),
        "windows_binary": gate_windows_binary(),
        "deployed_build": gate_deployed(),
    }
    reg = regression()
    gates.update(reg)

    overall = all(bool(g.get("pass")) for g in gates.values())
    report = {"iteration": "6B", "gates": gates, "overall": overall}
    (PLOTS / "validation_iter_6b.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False))

    for name, g in gates.items():
        print(f"{name:<26} {'PASS' if g.get('pass') else 'FAIL'}")
    print("overall", overall)
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
