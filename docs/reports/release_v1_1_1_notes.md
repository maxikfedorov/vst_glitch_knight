<p align="center">
  <img src="https://raw.githubusercontent.com/maxikfedorov/vst_glitch_knight/master/docs/images/releases/release_v1_1_1_banner.webp" alt="Glitch Knight v1.1.1 Release Banner" width="100%">
</p>

## Glitch Knight v1.1.1 — INSTINCT Hotfix

This release publishes the INSTINCT hotfix build on top of the v1.1.0 bohemian scroll release. The complete v1.1.0 notes and downloads are preserved below for continuity.

---

## Glitch Knight v1.1.0 — Bohemian Scroll Miniatures & Branding Refresh

`v1.1.0` replaces the vector scroll diagrams with **nine hand-painted bohemian grimoire miniatures** and refreshes the Glitch Knight brand assets.

### Added

- **Nine scroll miniatures** — one per Advanced tab plus five live `MUTATOR` Order pages: `I. SCREAM`, `II. CYBER`, `III. SHARD`, `IV. FORGE`, `V. VEIL`.
- All miniatures prepared reproducibly: signature-based source detection, `#14110D` alpha composite, exact square center crop, `512×512` LANCZOS resample, edge-aware vignette and TrueColor RGB JPEG at `q=86`.
- Auto-selection of `app_icon_src_v2`, `brand_crest_v2` and `nsis_header_src_v2`, with source MD5 recorded in the media JSON.
- New 7-layer 32-bit Glitch Knight icon, `512×512` RGBA crest and `150×57` 24-bit NSIS installer header.

### Changed

- `AlchemicalScroll` now decodes all nine JPEGs once, draws them in a strict 1:1 frame (`252×252` on tabs I/II/IV/V, `224×224` on III) with an engraved gold border, heraldic corner brackets and clickable `I…V` pills.
- `SCROLL III · SIGILLUM` shows a live Order subtitle that follows `CORE_ORDER` and the black rotary switch.
- The 30 Hz audio-meter repaint was removed; the scroll repaints only on tab or Order changes.
- `assets/` budget raised to `4.2 MB`; current total `4.182 MB`.
- Version raised to `1.1.0` in CMake, the plug-in target and the About overlay.

### Release QA

- `9/9` scroll states distinct, square and clear of headers, pills and brackets.
- Null Test `0.0`, Silence Sweep `< −120 dBFS`, Phase Comb `0.0035 dB`.
- `125/125` multi-sample-rate fuzz runs, `14/14` factory presets.
- Static MinGW build with **0** `libstdc++` / `libgcc` / `libwinpthread` DLL dependencies.

### Downloads

| File | Contents |
| :--- | :--- |
| `GlitchKnight_v1.1.0_Windows_x64_Setup.exe` | NSIS installer: VST3 in `Common Files\VST3`, Standalone, Start Menu shortcut, uninstaller |
| `GlitchKnight_v1.1.0_Windows_x64_Portable.zip` | VST3 bundle, Standalone `.exe`, `LICENSE`, portable instructions |
| `SHA256SUMS.txt` | SHA-256 checksums for both archives |

**Install:** insert Glitch Knight on the DI track *before* the amp sim or cab IR. No iLok, no online activation.

### Requirements

Windows 10/11 x64 and a VST3-capable DAW. GNU GPLv3.

---

### Hotfix build — INSTINCT toggle (2026-12-06)

This build refreshes the `INSTINCT` three-way toggle and fixes a rendering defect found in Ableton Live:

- Separate calibrated `sw_base` nut + three individually lit levers (`sw_lever_up/center/down`, `256×256`).
- Kinematic 60 Hz spring animation (~110 ms detent snap, ~150 ms full throw) and a narrow live shadow.
- Fixed a JUCE brush-alpha leak that drew `sw_base` at ~24 % opacity (muddy nut on Linux, effectively missing nut in Ableton Live). Every layer now uses `ScopedSaveState` with an explicit white/1.0 brush reset.
- Numeric QA: rendered/source base-ring ratio `0.9996`; `20/20` first-frame probes across 85–150 % UI scale and 1.0–2.0 physical scale; **13/13 gates PASS**.
- Tag `v1.1.0` and binaries: `b1b69a3` (the INSTINCT hotfix build).
