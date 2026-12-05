# Release Checklist — Glitch Knight `v1.0.0`

Operational checklist for publishing the first public build on GitHub.
Anything marked **[release owner]** must be done by the maintainer with repository
admin rights; the rest can be scripted from WSL2.

---

## 0. Pre-flight

- [ ] Working tree clean; no uncommitted experiments.
- [ ] `git pull --ff-only` on `main`; CI green.
- [ ] Engineering contour frozen: DSP, processor, UI and parameter registry approved
      by the Architect for this tag.
- [ ] `docs/reports/iter_3*_report.md`, `iter_4*`, `iter_5*` and the final
      `iter_6_report.md` exist with green gates.
- [ ] No `PLACEHOLDER` assets remain in `docs/reports/media_M2_assets.json`
      (`summary.placeholders == 0`) or every remaining slot is intentionally accepted.
- [ ] All five plates are green in `docs/reports/media_M2_assets.json`
      (`summary.plates_source_real == 5`, `summary.plates_pass == true`).

---

## 1. Repository metadata **[release owner]**

- [ ] **About:** short description →
      `Pre-Amp DI Signal Mutator for modern metal, thall and experimental guitar. VST3 / Standalone.`
- [ ] **Website:** link to the release or project page.
- [ ] **Social preview:** upload `docs/images/github_social_preview.png`
      (Settings → General → Social preview). It is validated at exactly `1280×640`.
- [ ] **Topics:** `vst3`, `audio-plugin`, `juce`, `cpp20`, `dsp`, `guitar`,
      `metal`, `thall`, `glitch`, `pre-amp`, `windows`.
- [ ] **License detection:** GitHub shows `GNU General Public License v3.0`
      from the root `LICENSE`.
- [ ] Issue templates and PR template visible under **New issue / New pull request**.
- [ ] `README.md` renders the hero banner, all five plates, both showcase images
      and every anchor correctly; no Mermaid block remains.

---

## 2. Media and screenshots

- [ ] Re-run the media pipeline and keep the JSON proof:

  ```bash
  .venv/bin/python src/scripts/prepare_media_assets.py
  # -> docs/reports/media_M2_assets.json, overall PASS
  ```

- [ ] **Release manual `Glitch_Knight_Codex_Manual.pdf`.** Once the final UI
      screenshots exist, typeset the printed codex from the five medieval plates
      (`docs/images/plate_1_signal_flow.webp` … `plate_5_dynamics_kinetics.webp`)
      plus `ui_front_panel.png`, `ui_advanced_drawer.png` and
      `ui_alchemical_visualizer.png`. Ship the PDF inside the NSIS
      `Setup.exe` (Start-menu shortcut) and in the Portable ZIP (`docs/` folder).
      Archive the build script and source layout under `docs/manual/`.
- [ ] Replace the commented UI slot in `README.md` (search for
      `SLOT: Real Plugin UI & Alchemical Visualizer screenshots`):

  ```text
  docs/images/ui_front_panel.png
  docs/images/ui_advanced_drawer.png
  docs/images/ui_alchemical_visualizer.png
  ```

  Remove the HTML comment and add the images at the
  *Pedal Showcase* section. Re-run the pipeline so the README link audit runs.
- [ ] Add audio demos (WAV/MP3 hosted in the release or a streaming link) under
      the *Audio Demos — Coming with v1.0.0* block; update the wording.
- [ ] Verify the hero banner still represents the shipped UI.

---

## 3. Version and changelog

- [ ] `project(GlitchKnight VERSION X.Y.Z ...)` in `CMakeLists.txt` matches the tag
      **[release owner: engineering contour]**.
- [ ] `CHANGELOG.md`: move `[Unreleased]` items into `## [1.0.0] — YYYY-MM-DD`,
      leave a fresh empty `[Unreleased]`.
- [ ] Installer version is passed at build time: `-DVERSION=1.0.0`.
- [ ] Annotated tag:

  ```bash
  git tag -a v1.0.0 -m "Glitch Knight v1.0.0"
  git push origin v1.0.0
  ```

---

## 4. Build and test

```bash
# Clean native validation tools
rm -rf build_linux
cmake -S . -B build_linux -DCMAKE_BUILD_TYPE=Release
cmake --build build_linux --target gk_cli gk_ui_snapshot -j"$(nproc)"

# Full headless matrix (Null, Silence, Clicks, Feedback, Multi-SR, Sweep, CPU)
.venv/bin/python src/scripts/validate_iter_2b.py

# Windows x64 VST3 + Standalone
rm -rf build_win
cmake -S . -B build_win \
  -DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-mingw-w64-x86_64.cmake \
  -DCMAKE_BUILD_TYPE=Release
cmake --build build_win --target GlitchKnight_VST3 GlitchKnight_Standalone -j"$(nproc)"

# Static-link sanity: no MinGW runtime DLLs
objdump -p "build_win/GlitchKnight_artefacts/Release/VST3/Glitch Knight.vst3/Contents/x86_64-win/Glitch Knight.vst3" \
  | grep "DLL Name"
# Expected: KERNEL32, USER32, GDI32, SHELL32, ole32, … — no libstdc++-6 / libgcc_s / libwinpthread
```

- [ ] `GetPluginFactory`, `InitDll`, `ExitDll` exports present.
- [ ] Plugin loads in Ableton Live, produces sound and passes a 30-minute soak.
- [ ] Installer dry-run compiles:

  ```bash
  makensis -V2 installer/glitch_knight_installer.nsi
  ```

---

## 5. Packaging

```bash
mkdir -p dist
# 1) Installer
makensis -V2 -DVERSION=1.0.0 installer/glitch_knight_installer.nsi
# -> dist/GlitchKnight_1.0.0_Windows_x64_Setup.exe

# 2) Portable ZIP (VST3 bundle + Standalone + LICENSE + README)
cd build_win/GlitchKnight_artefacts/Release
zip -r "$OLDPWD/dist/GlitchKnight_1.0.0_Windows_x64_Portable.zip" \
  "VST3/Glitch Knight.vst3" "Standalone/Glitch Knight.exe"
cd "$OLDPWD"
cp LICENSE README.md dist/ 2>/dev/null || true

# 3) Checksums
cd dist
sha256sum GlitchKnight_1.0.0_Windows_x64_Setup.exe \
          GlitchKnight_1.0.0_Windows_x64_Portable.zip > SHA256SUMS.txt
cat SHA256SUMS.txt
```

- [ ] Installer installs into `C:\Program Files\Common Files\VST3\GlitchKnight.vst3`.
- [ ] Uninstall removes the VST3 bundle, app, shortcuts and registry keys.
- [ ] Portable ZIP does not contain source, build caches or `.venv`.
- [ ] `SHA256SUMS.txt` matches the uploaded binaries.

---

## 6. GitHub Release

- [ ] Create a **draft** release, tag `v1.0.0`, target `main`.
- [ ] Title: `Glitch Knight v1.0.0 — Pre-Amp DI Signal Mutator`.
- [ ] Attach: Setup `.exe`, Portable `.zip`, `SHA256SUMS.txt`.
- [ ] Tick **Set as the latest release**.
- [ ] Paste release notes from the template below.
- [ ] Publish, then download each asset once and verify its SHA-256.

### Release notes template

```markdown
## GLITCH KNIGHT v1.0.0 — Pre-Amp DI Signal Mutator

**by FEDOROV**

First public release. Glitch Knight sits between your DI and your high-gain amp,
where intermodulation, IMD choking and pick transients actually happen.

### Included
- Windows x64 VST3 + Standalone
- Five Orders: SCREAM · CYBER · SHARD · FORGE · VEIL
- DI-Brain with CONSTANT / TAIL / STRIKE triggering
- SIEGE temporal core with tape-stop, pitch-up, random-chop and reverse
- PURGE amp-prep with 2× oversampled pre-saturation

### Install
1. Run `GlitchKnight_1.0.0_Windows_x64_Setup.exe`.
2. Rescan plugins in your DAW.
3. Insert Glitch Knight on the DI track **before** the amp sim / cab IR.

### Verification
- SHA-256: see `SHA256SUMS.txt`
- Null / silence / click / feedback / multi-SR gates: all PASS
- License: GNU GPLv3

### Known limitations
- Windows x64 only for this release.
- <add anything the Architect wants disclosed>

Full changelog: CHANGELOG.md
```

---

## 7. Post-release

- [ ] Pin the release announcement issue/discussion (if enabled).
- [ ] Verify badges in `README.md` still point to valid targets.
- [ ] Archive the release reports under `docs/reports/iter_6_report.md`.
- [ ] Open the next milestone (`v1.1.0`) and move `[Unreleased]` items.
- [ ] Back up `dist/` artifacts outside the repository (they are git-ignored).
