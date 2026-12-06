<div align="center">

<img src="docs/images/hero_banner.webp" alt="Glitch Knight — pre-amp DI signal mutator by FEDOROV" width="100%">

# GLITCH KNIGHT

**by FEDOROV**

*Pre-Amp DI Signal Mutator for Modern Metal, Thall & Experimental Guitar*

[![VST3 / Standalone](https://img.shields.io/badge/format-VST3%20%2F%20Standalone-9E2A2B?style=flat-square)](#installation--building-from-source)
[![Windows x64](https://img.shields.io/badge/platform-Windows%20x64-0F1115?style=flat-square)](#installation--building-from-source)
[![C++20 / JUCE 7](https://img.shields.io/badge/C%2B%2B20-JUCE%207.0.12-C9A24B?style=flat-square)](#engineering--dsp-highlights)
[![License: GPLv3](https://img.shields.io/badge/license-GPLv3-D8C7A4?style=flat-square)](LICENSE)
[![Zero-Latency Pre-Amp](https://img.shields.io/badge/latency-zero--latency%20pre--amp-9E2A2B?style=flat-square)](#engineering--dsp-highlights)
[![Status](https://img.shields.io/badge/status-v1.1.0%20%C2%B7%20released-9E2A2B?style=flat-square)](#project-status)
[![Parameters](https://img.shields.io/badge/parameters-53-C9A24B?style=flat-square)](#engineering--dsp-highlights)
[![Presets](https://img.shields.io/badge/factory%20presets-14-0F1115?style=flat-square)](#project-status)

**Philosophy** · [Why Pre-Amp?](#why-pre-amp) · [Sound Scenarios](#six-signature-scenarios) · [The Five Orders](#the-five-orders-mode--control-reference) · [Controls](#face-controls) · [Architecture](#engineering--dsp-highlights) · [Build & Install](#installation--building-from-source)

</div>

---

## Project status

> **Glitch Knight `v1.1.0` — released (2026-12-06).**
> The DSP foundation, the five `MODE` archetypes (*Harmonic Mutator*), the
> Alchemical Advanced UI and the release toolchain are complete and verified by
> the headless test matrix. `v1.1.0` replaces the vector scroll diagrams with
> **nine bohemian grimoire miniatures** and ships refreshed Glitch Knight
> branding (icon, crest and installer header). The Windows x64 build ships as a
> VST3 + Standalone pair with a signed-off NSIS installer and portable ZIP.
>
> - **53** automatable parameters, **14** factory presets, **5** Orders.
> - **9** hand-painted scroll miniatures: five tabs plus five live Order states.
> - **Zero-Idle Hibernation** cuts idle CPU to roughly **1/4** (`~4×`
>   speed-up) with a zero-sample wake latency.
> - Statically linked MinGW build: **0** `libstdc++` / `libgcc` /
>   `libwinpthread` DLL dependencies.
> - Full numerical QA: Null Test `0.0`, Silence Sweep `< −120 dBFS`,
>   `125/125` multi-sample-rate fuzz runs, `14/14` preset peak audit.

---

<a id="why-pre-amp"></a>

## Why Pre-Amp?

Most guitar effects live after the amplifier. Glitch Knight does not. It sits
between the guitar's **DI signal** and the **high-gain amplifier**, and mutates
the performance *before* the gain stage ever sees it.

That position changes the physics of the result:

- **Intermodulation happens inside the amp.** Feeding a detuned or ring-modulated
  DI into a high-gain input makes the amplifier generate sum and difference
  tones (`f1 ± f2`) that no post-FX stereo plugin can recreate. The guitar and
  the electronics fuse into one aggressive synth-guitar voice — the territory of
  Northlane's *Anemoia*, Mirar and Humanity's Last Breath.
- **IMD choking uses the amp as a compressor.** A frozen glitch buffer and a live
  palm-muted riff share one gain stage. Loud pick attacks physically push the
  drone aside and "chew" it, giving an industrial sidechain without a compressor.
- **The DI keeps its transients.** Before saturation, the pick attack is still
  intact. Glitch Knight can separate `STRIKE` from `TAIL` from the DI alone,
  independent of pickup output, and restore pick bite after blurring effects.

The output is deliberately **mono-in → mono-out** by default, so a mutated signal
never collapses into a phase-hole at the input of a mono guitar amp or amp sim.

<img src="docs/images/plate_2_preamp_alchemy.webp" alt="Medieval plate: Alchemy of Pre-Amp Mutation — intermodulation distortion and IMD choking inside the amplifier" width="100%">

<p align="center"><sub><em>Plate II — Alchemy of Pre-Amp Mutation: IMD &amp; Choking.</em></sub></p>

### Plate I — Full Pre-Amp Signal Flow

The whole chain, drawn as a single medieval schematic: input conditioning, the
`SIEGE` temporal core, the five-Order harmonic mutator and the `PURGE` amp-prep
stage, with the level-independent DI-Brain modulating all three.

<img src="docs/images/plate_1_signal_flow.webp" alt="Medieval schematic plate: complete Glitch Knight pre-amp DSP signal flow from DI input through SIEGE, the five-Order mutator and PURGE to the high-gain amp" width="100%">

<p align="center"><sub><em>Plate I — Full Pre-Amp DSP Signal Flow.</em></sub></p>

<img src="docs/images/promo_studio_rig.webp" alt="Glitch Knight in a pre-amp studio signal chain" width="100%">

<p align="center"><sub><em>Where it lives: between the guitar DI and the high-gain amplifier, before the gain stage sees the performance.</em></sub></p>

---

## Pedal Showcase

<img src="docs/images/pedal_showcase.webp" alt="Glitch Knight pedal — medieval fresco enclosure" width="100%">

The enclosure and the artwork speak one visual language: an illuminated alchemical
scroll where signal paths are drawn as pilgrimage routes and every control is an
instrument of transmutation.

<img src="docs/images/promo_alchemical_signal.webp" alt="Alchemical signal scroll — the five Orders rendered as a medieval manuscript" width="100%">

<p align="center"><sub><em>The alchemical signal scroll — the visual key to the five Orders.</em></sub></p>

<!-- Released UI showcase -->

### The released instrument

Three unretouched captures from the `v1.1.0` build at `150 %` (`1440 × 1080`):
the closed front panel, the **III. MUTATOR** grimoire page and the
**IV. AMP-PREP** page with a live `PURGE` link card.

<img src="docs/images/ui_front_panel.webp" alt="Glitch Knight v1.1.0 front panel: preset 01 I. SCREAM +24 Lead, ENGAGE LED lit, input and output meters showing live signal" width="100%">

<p align="center"><sub><em>The closed relic: preset <code>01 · I. SCREAM — +24 Lead</code>, <code>ENGAGE</code> lit, live <code>IN / OUT</code> meters.</em></sub></p>

<img src="docs/images/ui_advanced_mutator.webp" alt="Glitch Knight Advanced drawer, III. MUTATOR tab, with circular spotlight cut-outs over the macro knobs and a bohemian SCROLL III miniature for the SCREAM Order" width="100%">

<p align="center"><sub><em>Advanced · III. MUTATOR — circular spotlight cut-outs and the bohemian <code>SCROLL III · SIGILLUM</code> miniature (SCREAM).</em></sub></p>

<img src="docs/images/ui_advanced_ampprep.webp" alt="Glitch Knight Advanced drawer, IV. AMP-PREP tab, with the PURGE knob spotlit, SCROLL IV bohemian miniature and a live PURGE LINK ACTIVE card" width="100%">

<p align="center"><sub><em>Advanced · IV. AMP-PREP — spotlight on <code>PURGE</code>, the <code>SCROLL IV · CLYPEUS</code> miniature and the live <code>PURGE LINK ACTIVE</code> card.</em></sub></p>

> **Audio demos.** The six benchmark scenarios below are reproducible offline
> through the Amp-in-the-Loop proxy (`DI → Glitch Knight → high-gain waveshaper
> + reference 4×12 IR`). Render any scenario without a DAW:
>
> ```bash
> ./build_linux/gk_cli --in data/test_inputs/di_chug_dropE.wav \
>   --out data/iter_local/wet_di.wav --param CORE_ORDER=0 --param CORE_DISCORD=17
> .venv/bin/python src/scripts/reamp_proxy.py \
>   --in data/iter_local/wet_di.wav --out data/iter_local/reamped.wav
> ```
>
> The repository intentionally keeps no heavy `.wav` files; every demo is one
> command away and regenerated deterministically from the test inputs.

---

## Six Signature Scenarios

Each scenario is reachable from the front panel, without opening the Advanced
drawer. Values are starting points, not presets set in stone.

| # | Scenario | Order / Trigger | Starting point | What the amp hears |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Northlane / HLB `+24` Synth-Lead** | `I. SCREAM` · `CONSTANT` | `DISCORD −1 st`, `PURGE 70 %` | Poisoned `+23` intermodulation over the `+24` whammy, metallic slapback comb, cleaned low end, readable attack |
| 2 | **Mirar Cyber-Scream / Industrial Texture** | `II. CYBER` · `CONSTANT` or `STRIKE` | `WRATH 55 %`, `DECAY 40 %`, `PURGE 80 %` | Laser-like inharmonic scrape from ring mod, frequency shift and controlled sample-rate crush — no ultrasonic sand |
| 3 | **Kinetic Raptio Breakdown** | hold `SIEGE` | `CLEAVE 1/16` (or 40–80 ms), `DECAY 65 %` | Seamless buffer capture with smooth degradation, tape-stop and drifting comb inside the distortion |
| 4 | **IMD-Choking Drone** | `SIEGE` latch / hold | `CLEAVE 8–15 ms`, `PURGE 75 %` | A captured high harmonic or dissonance; live low riffs duck and tear the drone inside one amp |
| 5 | **Tuned Scrapes** | `IV. FORGE` | `DISCORD` tuned to the key (or MIDI note) | Karplus–Strong resonance turns muted-string percussion into pitched metallic hits |
| 6 | **Dynamic Hands & Corrupted Clean** | `TAIL` / `STRIKE`, or `V. VEIL` | A: fast riffs stay clean, long notes bloom. B: `PURGE 10 %`, `Mix 40 %` | A: mutation only on tails or on the first 20–50 ms of a hit. B: detuned tape-comb, soft lo-fi, rare memory dropouts |

---

## The Five Orders (`MODE`) & Control Reference

`ORDER` is a five-position rotary. Changing it warms the incoming slot and
crossfades linearly over 15–20 ms, so switching Orders never clicks in a
high-gain amp.

<img src="docs/images/plate_3_five_orders.webp" alt="Medieval codex plate: the five Orders — SCREAM, CYBER, SHARD, FORGE and VEIL — drawn as alchemical figures" width="100%">

<p align="center"><sub><em>Plate III — Codex of the Five Orders.</em></sub></p>

| Position | Order | Character | Mutator engine |
| :--- | :--- | :--- | :--- |
| **I** | **SCREAM** | Serrated, vocal, intervals | Dual-head delay-line pitch shifter, 18–25 ms window, cosine crossfade; micro-detune ±50 cents and dissonant/octave steps |
| **II** | **CYBER** | Laser, industrial, non-harmonic | Ring modulator + quadrature frequency shifter + sample-rate / bit reducer, MIDI-trackable |
| **III** | **SHARD** | Glass, comb, metallic | Short comb resonator, 1.5–25 ms, damped feedback |
| **IV** | **FORGE** | Tuned metal percussion | Karplus–Strong resonator locked to `T = 1/f_note`, E1–E4, `tanh` + DC blocker inside the loop |
| **V** | **VEIL** | Corrupted clean, lo-fi | Detuned tape-comb, soft degradation, sparse micro-dropouts |

### Face Controls

<img src="docs/images/plate_4_anatomy_relic.webp" alt="Medieval anatomical plate: the relic's face panel — WRATH, DISCORD, CLEAVE, DECAY, PURGE, INSTINCT, ORDER, ENGAGE and SIEGE" width="100%">

<p align="center"><sub><em>Plate IV — Anatomy of the Relic.</em></sub></p>

| Control | Range | Function |
| :--- | :--- | :--- |
| **WRATH** | `0–100 %`, `x^1.8` | Depth and aggression of the active Mutator Order |
| **DISCORD** | `0–100 %`, contextual | Interval, ring/frequency-shift frequency, comb length or FORGE note — one master control per Order |
| **CLEAVE** | `5–250 ms` log, or BPM divisions | `SIEGE` loop length; BPM-syncable in Advanced |
| **DECAY** | `0–100 %`, exponential | Degradation speed, tape-stop and modulation chaos |
| **PURGE** | `0–100 %` | Pre-amp hygiene: sub cut, high-shelf sand cut, 2.2 kHz mid focus, pick-transient return |
| **INSTINCT** | `CONSTANT` / `TAIL` / `STRIKE` | DI-Brain trigger: always, only on sustained tails, or only on the attack |
| **ORDER** | `I–V` | Selects SCREAM / CYBER / SHARD / FORGE / VEIL |
| **ENGAGE** | latch + LED | Master active bypass, MIDI-automatable |
| **SIEGE** | momentary (latch in Advanced) + LED | Buffer capture / freeze layer on top of any Order |

### Advanced Drawer

Five tabs sit behind the front panel and never block the six core scenarios:

| Tab | Contents |
| :--- | :--- |
| **I. INPUT & BRAIN** | Input trim, gate threshold/release, Brain sensitivity, fast/slow detector windows, analysis band |
| **II. TEMPORAL (SIEGE)** | Momentary/latch, BPM sync and division, 1–8 ms crossfade, zero-crossing snap, drift shape (tape-stop / pitch-up / random chop / reverse), thru/duck, loop feedback |
| **III. MUTATOR** | Pitch mix and smooth/stepped pitch, comb delay/feedback, ring↔frequency-shift morph, bit depth, sample-rate reduction, MIDI pitch follow |
| **IV. AMP-PREP (PURGE)** | Manual HPF/LPF, mid-focus frequency/gain, pick-transient blend, 2× oversampled pre-saturation drive |
| **V. ROUTING & MIDI** | Stage order (`Temporal→Mutator` / `Mutator→Temporal`), optional stereo spread, MIDI channel and note range |

---

## Engineering & DSP Highlights

- **Zero-Point Law.** Every non-linearity subtracts its value at zero:
  `y(x) = f(x, G, b) − f(0, G, b)`. Sweeping every control over digital silence
  produces a peak below `−120 dBFS` — no DC pop when a knob moves.
- **Causal, level-independent DI-Brain.** A 150 Hz–4 kHz band-limited copy is
  analysed with fast/slow envelopes. The *difference* drives `STRIKE` / `TAIL` /
  `ENVELOPE`, so a quiet single-coil and a hot active pickup trigger the same.
  Verified correlation of `0.998` across a 12 dB input-level change.
- **2× oversampled Pre-Sat.** The amp-prep saturation runs at 2× with alias
  measurements in the `1e-6` range, keeping the fizz out of the top octave.
- **Seamless `SIEGE`.** A power-of-two ring buffer, 4-point Lagrange
  interpolation, 3 ms Hann micro-crossfade and optional zero-crossing snap.
  Four drift shapes, thru/duck mixing and loop feedback capped below unity.
- **Mono-in → mono-out phase hygiene.** The wet path stays mono; the dry path
  preserves the host layout. Optional stereo spread is reserved for clean and
  synth use.
- **Safety Cage.** DC blockers, denormal guards, `std::isfinite` resets and a
  soft limiter with a `−0.1 dBFS` ceiling; feedback loops stay below `1.0`.
- **Headless verification.** `gk_cli` renders WAVs and scripted parameter events;
  a Python **Amp-in-the-Loop** proxy reamps every render through a fixed
  high-gain waveshaper and reference IR. Null, silence-sweep, click,
  feedback-torture, multi-sample-rate and CPU-RTF gates run without a DAW.

<details>
<summary><strong>Deep Dive Diagram: DI-Brain, SIEGE Kinetics &amp; PURGE Hygiene (Plate V)</strong></summary>

<br>

<img src="docs/images/plate_5_dynamics_kinetics.webp" alt="Medieval engineering plate: DI-Brain transient split, SIEGE kinetic drift and PURGE spectral hygiene" width="100%">

<p align="center"><sub><em>Plate V — DI-Brain Transient Split, SIEGE Kinetic Drift &amp; PURGE Hygiene.</em></sub></p>

The plate traces the three systems that make the pre-amp position work: the
level-independent `STRIKE`/`TAIL` split of the DI-Brain, the four drift shapes
and loop-feedback damping of the `SIEGE` temporal core, and the sub-cut,
sand-shelf and 2.2 kHz mid-focus stages of `PURGE`.

</details>

---

<a id="installation--building-from-source"></a>

## Installation & Building from Source

### For musicians (Windows x64)

1. Download the latest **Windows x64 Setup** or **Portable ZIP** from
   **[GitHub Releases](https://github.com/maxikfedorov/vst_glitch_knight/releases)**.
2. Run `GlitchKnight_vX.Y.Z_Windows_x64_Setup.exe`. The installer copies the
   VST3 bundle to `C:\Program Files\Common Files\VST3\GlitchKnight.vst3`,
   installs the Standalone app, and registers an uninstaller.
3. In Ableton Live, rescan plugins and insert **Glitch Knight** on the DI track
   *before* the amp sim / cab IR.
4. Prefer a per-user install? The Portable ZIP contains the same VST3 bundle;
   copy it to `%LOCALAPPDATA%\Programs\Common\VST3\`.

> Requires a 64-bit Windows 10/11 host and a VST3-capable DAW. No iLok, no
> online activation.

### For developers (WSL2 → Windows x64)

**Prerequisites:** WSL2 Ubuntu, CMake ≥ 3.22, Ninja or Make, GCC/Clang for the
Linux stands, MinGW-w64 with the POSIX thread model, Python 3.10+.

```bash
# 1. Clone with the pinned JUCE 7.0.12 dependency
git clone --recursive https://github.com/maxikfedorov/vst_glitch_knight.git
cd GlitchKnight
git submodule update --init --recursive

# 2. Python environment for validation scripts
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 3. Native Linux tools (headless CLI + offscreen UI snapshot)
cmake -S . -B build_linux -DCMAKE_BUILD_TYPE=Release
cmake --build build_linux --target gk_cli gk_ui_snapshot -j"$(nproc)"

# 4. Windows x64 VST3 + Standalone (cross-compiled, statically linked)
cmake -S . -B build_win \
  -DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-mingw-w64-x86_64.cmake \
  -DCMAKE_BUILD_TYPE=Release
cmake --build build_win --target GlitchKnight_VST3 GlitchKnight_Standalone -j"$(nproc)"
```

**Linux validation stand**

```bash
# Digital-null check, parameter sweeps and metrics
./build_linux/gk_cli --in data/test_inputs/di_chug_dropE.wav \
  --out data/iter_local/wet_di.wav --param CORE_ORDER=1

# Regenerate release media from user/media/ (idempotent)
.venv/bin/python src/scripts/prepare_media_assets.py
```

Architecture, DSP mathematics and parameter contracts live in
[`docs/MANIFEST.md`](docs/MANIFEST.md) and
[`docs/PARAMETER_REGISTRY.md`](docs/PARAMETER_REGISTRY.md). Windows deployment
details are in [`docs/DEPLOY_VST3.md`](docs/DEPLOY_VST3.md).

---

## License & Credits

Glitch Knight is free software released under the
**[GNU General Public License v3.0](LICENSE)**. You may use, study, share and
modify it; derivative works must remain under the same license.

Built with **[JUCE 7.0.12](https://juce.com/)** (GPLv3 option). Medieval visual
language is an original commission for this project. Product concept, DSP
architecture and sound design: **FEDOROV**.

<div align="center">
  <img src="docs/images/brand_crest.png" alt="House FEDOROV crest" width="120">
  <br>
  <sub>GLITCH KNIGHT · PRE-AMP DI SIGNAL MUTATOR · v1.1.0 RELEASED</sub>
</div>
