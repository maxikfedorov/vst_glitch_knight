# Changelog

All notable changes to **Glitch Knight by FEDOROV** are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project adheres to [Semantic Versioning](https://semver.org/).

The first public release was **`v1.0.0`** (2026-12-06); **`v1.1.0`** is the
current release. Earlier engineering milestones are kept below as an untagged
log for transparency.

## [Unreleased]

### Changed

- **INSTINCT three-way toggle rebuilt** from the new 2×2 reference sheet:
  a separately rendered metal base plus three individually lit levers
  (`sw_lever_up`, `sw_lever_center`, `sw_lever_down`). Border flood-fill keeps
  every specular highlight intact (`0` internal holes), all hinges are pinned
  to `(128,128)` within `0.88 px`. All four sprites are used exactly as
  supplied by the sheet, with no lighting gain or colour correction.
- **Kinematic 60 Hz spring animation** with a `~110 ms` detent snap,
  `~150 ms` full throw, `~6 %` overshoot and a dynamic drop shadow; the timer
  stops completely at rest.
- The legacy `sw_center` / `sw_up` / `sw_down` asset trio is retired in favour
  of the four calibrated sprites (`assets/` stays inside `4.2 MB`).

### Fixed

- **INSTINCT base nut was rendered at ~24 % opacity** because the static
  shadow's `black.withAlpha(0.24)` brush leaked into the following
  `Graphics::drawImage` (JUCE multiplies image alpha by the current brush
  alpha). Every toggle layer now uses `ScopedSaveState` with an explicit
  white/1.0 reset; a new numeric gate keeps `rendered/source` in
  `[0.92, 1.05]` and verifies the first paint at 85–150 % UI scale and
  1.0–2.0 physical scale. This also fixes the “missing nut” in Ableton Live.

## [1.1.0] - 2026-12-06

### Added

- **Nine bohemian grimoire miniatures** replace the vector scroll diagrams:
  one per Advanced tab plus five live `MUTATOR` Order pages (`SCREAM`, `CYBER`,
  `SHARD`, `FORGE`, `VEIL`). Sources are composited on `#14110D`, center-cropped
  to square, resized to `512×512` and encoded as TrueColor RGB JPEG (`q=86`).
- **Refreshable branding pipeline:** `app_icon_src_v2`, `brand_crest_v2` and
  `nsis_header_src_v2` are auto-detected ahead of the base names, with source
  MD5 recorded in `media_M2_assets.json`.
- **New Glitch Knight icon** (7-layer 32-bit ICO), `512×512` RGBA crest and
  `150×57` 24-bit NSIS header.

### Changed

- `AlchemicalScroll` now caches all nine JPEGs once, draws them in a strict
  1:1 frame with an engraved inner border, and repaints only on tab or
  `CORE_ORDER` changes (the 30 Hz audio-meter repaint was removed).
- `SCROLL III · SIGILLUM` keeps five clickable `I…V` pills with a dynamic
  Order subtitle; the engraved page is `224×224` there and `252×252` on the
  other tabs.
- `assets/` budget raised to `4.2 MB` for the hand-painted miniatures.
- Version raised to `1.1.0` in CMake, the plug-in target and the About overlay.

### Fixed

- Scroll headers and pills are numerically verified to stay clear of the
  illustration, corner brackets and panel edges.

## [1.0.0] - 2026-12-06

### Added

- **Five Harmonic Mutator Orders** — `I. SCREAM`, `II. CYBER`, `III. SHARD`,
  `IV. FORGE`, `V. VEIL` — with a warmed two-slot engine and a linear 20 ms
  crossfade, so Order changes never click inside a high-gain amp.
- **BACF-SOLA** dual-head pitch shifter with adaptive 20–60 ms windows,
  **Niemitalo Hilbert** quadrature frequency shifter, **Thiran**
  Karplus–Strong loop-delay correction and a **4-envelope SPL-DET** DI-Brain
  (`STRIKE` / `TAIL` / `ENVELOPE`), level-independent across pickups.
- **`SIEGE` temporal core** — power-of-two ring buffer, 4-point Lagrange
  interpolation, 3 ms Hann micro-crossfade, zero-crossing snap, four drift
  shapes, thru/duck and loop feedback capped below unity.
- **`PURGE` amp-prep** — sub cut, high-shelf sand cut, 2.2 kHz mid focus,
  pick-transient return and 2× oversampled Pre-Sat under the Zero-Point Law.
- **Zero-Idle Hibernation** — enters sleep after 2 s below `−96 dBFS` in and
  `−100 dBFS` out, flushes state and wakes in 0 samples; idle CPU drops by
  `~3.97×`.
- **Advanced Drawer with five tabs** and the **Alchemical Signal Scroll**
  visualiser; exact 150 % HiDPI capture path and discrete scale presets.
- **MIDI CC Learn** with per-parameter routing, note range and pitch-bend range.
- **14 factory presets** covering the six benchmark scenarios, all peaking at
  or below `−1.5 dBFS`.
- **Release toolchain:** `src/scripts/build_release_artifacts.sh`,
  `release_ui_showcase_collage.png`, TrueColor README screenshots, NSIS
  Modern UI 2 installer with embedded knight icon, Portable ZIP and
  `SHA256SUMS.txt`.

### Changed

- UI spacing pass: Top System Bar rebalanced to `960×48`, card air
  `13/11 px`, legibility `143` ROI with a minimum `5.76:1` active contrast.
- Windows toolchain hardened: `-O3 -fno-math-errno -ffp-contract=fast`,
  universal SSE2/SSE4.1, static MinGW runtime, 0 `libstdc++` / `libgcc` /
  `libwinpthread` DLL dependencies, stripped exports verified.
- Project, plug-in and About overlay versions raised to `1.0.0`.

### Fixed

- `SIGNAL ORDER` cell padding, `NOTE MIN/MAX` vertical drag and A>B copy-flash
  alignment (`217…268` inside the `216…270` cluster).
- Tooltip double-render and opaque corners; gate-off legibility raised to
  `3.68:1` while linked-dim stays `5.18:1`.

### Security

- No iLok, no online activation, no telemetry. Safety Cage (`NaN`/`Inf` flush,
  denormal guards, DC blockers, `−0.1 dBFS` master ceiling) remains always on.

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

- **Latest:** [`v1.1.0`](https://github.com/maxikfedorov/vst_glitch_knight/releases/tag/v1.1.0) — 2026-12-06.
- **Previous:** [`v1.0.0`](https://github.com/maxikfedorov/vst_glitch_knight/releases/tag/v1.0.0) — 2026-12-06.
- **Repository:** <https://github.com/maxikfedorov/vst_glitch_knight>
