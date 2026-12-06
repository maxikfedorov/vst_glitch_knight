# Changelog

All notable changes to **Glitch Knight by FEDOROV** are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project adheres to [Semantic Versioning](https://semver.org/).

The first public release will be **`v1.0.0`**. Until then, changes are grouped
under `[Unreleased]`, with an untagged milestone log for engineering
transparency.

## [Unreleased]

### Added

- **Media & branding (Iteration M1):** English flagship `README.md`, GNU GPLv3
  `LICENSE`, GitHub issue/PR templates, release checklist, and an idempotent
  Python media pipeline (`src/scripts/prepare_media_assets.py`) that produces
  web images, a 7-layer Windows `.ico` and 24-bit NSIS bitmaps with JSON
  validation.
- **NSIS installer script** (`installer/glitch_knight_installer.nsi`): Modern UI 2,
  x64, admin install into `Common Files\VST3`, Start Menu shortcut, uninstaller
  and Add/Remove Programs registration.

### In progress

- **Iteration 3A / 3B — Harmonic Mutator:** the five Orders (SCREAM, CYBER,
  SHARD, FORGE, VEIL) are under active development. Nothing in this section is
  claimed as shipped.

---

## Pre-release milestone log (untagged)

These milestones are internal engineering checkpoints, not public releases.
Source of truth: `docs/reports/iter_*_report.md`.

### Iteration 2B — C++20 DSP Foundation (`04fb0fa`)

- Implemented `InputStage`, `DiBrain`, `TemporalCore` (`SIEGE`), `AmpPrepStage`
  (`PURGE` + Pick-Tap + 2× Pre-Sat), `SafetyLimiter` and `ParamSmoother` in
  `src/dsp/`.
- Added `gk_cli` scripted events (`--event <sec>:<PARAM>=<VALUE>`) and `--bpm`;
  BPM and MIDI are forwarded by the processor.
- Validation: Null Test, Silence Sweep, clickless `ENGAGE`/`SIEGE`, feedback
  torture, dead-control audit (34/34), sweep smoothness, 12/12 multi-SR ×
  multi-block runs, max RTF `0.0091`; Windows VST3/Standalone rebuilt, stripped,
  verified for MinGW DLL independence and deployed.

### Iteration 2A — DSP Foundation RFC and Python calibration (`f9ecbe3`)

- Designed and calibrated Stage 0, DI-Brain, `SIEGE` and `PURGE` in Python.
- Confirmed Lagrange-4 timing, level-independent Brain detection, 3 ms Hann
  seam suppression, feedback stability and a 2× oversampling recommendation for
  Pre-Sat.

### Iteration 1B — End-to-end skeleton (`3ad7a27`)

- CMake targets `gk_dsp`, `GlitchKnightAssets`, `gk_ui`, `GlitchKnight_VST3`,
  `GlitchKnight_Standalone`, `gk_cli`, `gk_ui_snapshot`.
- Full APVTS `ParameterLayout` and flat POD `ParameterSnapshot`; transparent
  pass-through with a digital-null bypass.
- Linux CLI and offscreen UI snapshot; first Windows x64 cross-build with static
  linking, strip and export verification.

### Iteration 1A — Environment, assets and DI audit (`48ad297`)

- WSL2 toolchain audit (MinGW posix, Wine, NSIS), isolated `.venv`,
  `requirements.txt`, `bootstrap_env.sh`.
- Numerical CV audit of 12 art assets and audio audit of 4 DI samples; initial
  APVTS registry draft and iteration roadmap.

---

## Release links

- **Latest:** not released yet — the project is preparing `v1.0.0`.
- **Repository:** <https://github.com/maxikfedorov/vst_glitch_knight>
