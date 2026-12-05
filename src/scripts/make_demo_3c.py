#!/usr/bin/env python3
"""Build the Iteration 3C listening set.

Outputs (dist/iter_3C_demo):
  00_demo_reel_3c.wav          dry -> wet -> reamped for all six scenes
  00_ab_3b_vs_3c_reamped.wav   3B vs 3C reamped A/B
  07_bacf_octave_ab.wav        fixed window vs BACF-SOLA, +12 octave
  08_phase_50_50_ab.wav        3B vs 3C, SYS_MIX 50%, drive 50%
  scene_XX_*.wav               individual dry / wet / reamped files
  README.txt                   listening notes

All montage segments are RMS-matched and peak-limited to -1 dBFS so the
comparison is about tone, not level. 44.1 kHz / PCM_24 / stereo.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_iter_3c as V  # noqa: E402

CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
OLD_CLI = Path("/tmp/opencode/gk3b/build_linux/gk_cli_artefacts/Release/gk_cli")
OUT = ROOT / "dist" / "iter_3C_demo"
TMP = ROOT / ".temp" / "iter_3C_demo"
DATA3C = ROOT / "data" / "iter_3C"
DATA3B = ROOT / "data" / "iter_3B"
for p in (OUT, TMP):
    p.mkdir(parents=True, exist_ok=True)

SCENES = [
    ("01_northlane_scream_plus24", "lead", "SCREAM +24: pitch accuracy, less warble"),
    ("02_mirar_cyber_chug", "chug", "CYBER: cleaner Hilbert images, less sand"),
    ("03_raptio_kinetic_breakdown", "chug", "SHARD: punchier, less alias"),
    ("04_imd_choking_drone", "chug", "IMD drone: tighter sub, clearer pick"),
    ("05_forge_tuned_scrapes_midi", "scrapes", "FORGE: even brightness, metallic dispersion"),
    ("06_veil_corrupted_clean", "clean", "VEIL: smoother lo-fi, less harsh"),
]
SR = 44100


def load(path: Path) -> np.ndarray:
    d, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if sr != SR:
        import scipy.signal as sig
        g = np.gcd(SR, sr)
        d = np.stack([sig.resample_poly(d[:, c], SR // g, sr // g)
                      for c in range(d.shape[1])], axis=1)
    if d.shape[1] == 1:
        d = np.repeat(d, 2, axis=1)
    return d


def rms(x):
    return float(np.sqrt(np.mean(x ** 2) + 1e-15))


def prep(x: np.ndarray, rms_db: float, peak_db: float = -1.0) -> np.ndarray:
    y = np.array(x, dtype=np.float64, copy=True)
    if len(y) > 32:
        fade = min(int(0.006 * SR), len(y) // 4)
        y[:fade] *= np.linspace(0.0, 1.0, fade)[:, None]
        y[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    g = 10.0 ** (rms_db / 20.0) / (rms(y) + 1e-15)
    y *= g
    pk = float(np.max(np.abs(y)) + 1e-15)
    ceil = 10.0 ** (peak_db / 20.0)
    if pk > ceil:
        y *= ceil / pk
    return y


def silence(sec: float) -> np.ndarray:
    return np.zeros((int(round(sec * SR)), 2))


def cut(x: np.ndarray, start: float, dur: float) -> np.ndarray:
    a = int(round(start * SR))
    b = min(len(x), a + int(round(dur * SR)))
    if b <= a:
        return x[: int(round(dur * SR))]
    return x[a:b]


def write(path: Path, x: np.ndarray):
    sf.write(str(path), x.astype(np.float32), SR, subtype="PCM_24")
    print(f"  {path.name}: {len(x)/SR:.1f}s peak {20*np.log10(np.max(np.abs(x))+1e-15):.2f} dBFS")


def run_cli(cli: Path, inp: Path, out: Path, params: dict, env=None):
    cmd = [str(cli), "--in", str(inp), "--out", str(out)]
    for k, v in params.items():
        cmd += ["--param", f"{k}={v}"]
    subprocess.run(cmd, check=True, capture_output=True, text=True, env=env)


def main():
    # --- individual files -------------------------------------------------
    inputs = V.V.short_inputs()
    for name, key, _ in SCENES:
        idx = name[:2]
        dry = prep(load(inputs[key]), -20.0)
        wet = prep(load(DATA3C / f"wet_{name}.wav"), -20.0)
        reamp = prep(load(DATA3C / f"reamped_{name}.wav"), -16.0)
        write(OUT / f"scene_{idx}_dry.wav", dry)
        write(OUT / f"scene_{idx}_wet.wav", wet)
        write(OUT / f"scene_{idx}_reamped.wav", reamp)

    # --- demo reel: dry -> wet -> reamped --------------------------------
    print("[reel]")
    parts = [silence(0.2)]
    for name, key, _ in SCENES:
        idx = name[:2]
        parts += [cut(load(OUT / f"scene_{idx}_dry.wav"), 0.2, 2.2),
                  silence(0.25),
                  cut(load(OUT / f"scene_{idx}_wet.wav"), 0.2, 2.8),
                  silence(0.25),
                  cut(load(OUT / f"scene_{idx}_reamped.wav"), 0.2, 2.8),
                  silence(0.8)]
    reel = np.concatenate(parts, axis=0)
    reel = prep(reel, -18.0, -1.0)
    write(OUT / "00_demo_reel_3c.wav", reel)

    # --- 3B vs 3C reamped A/B -------------------------------------------
    print("[A/B 3B vs 3C]")
    parts = [silence(0.2)]
    for name, key, _ in SCENES:
        b = prep(cut(load(DATA3B / f"reamped_{name}.wav"), 0.3, 3.0), -16.0)
        c = prep(cut(load(DATA3C / f"reamped_{name}.wav"), 0.3, 3.0), -16.0)
        parts += [b, silence(0.3), c, silence(0.8)]
    ab = prep(np.concatenate(parts, axis=0), -18.0, -1.0)
    write(OUT / "00_ab_3b_vs_3c_reamped.wav", ab)

    # --- BACF octave: fixed window vs BACF-SOLA -------------------------
    print("[BACF]")
    tone = TMP / "tone82.wav"
    t = np.arange(int(4.0 * SR)) / SR
    sf.write(str(tone), 0.12 * np.sin(2 * np.pi * 82.407 * t), SR, subtype="PCM_24")
    params = {"CORE_ORDER": 0, "CORE_DISCORD": 1.0, "CORE_WRATH": 1.0,
              "CORE_PURGE": 0.0, "ADV_COMB_FEEDBACK": 0.0, "ADV_PITCH_MIX": 100.0}
    off = TMP / "bacf_off.wav"
    on = TMP / "bacf_on.wav"
    env_off = dict(os.environ, GK_DISABLE_BACF="1")
    env_on = dict(os.environ)
    env_on.pop("GK_DISABLE_BACF", None)
    run_cli(CLI, tone, off, params, env_off)
    run_cli(CLI, tone, on, params, env_on)
    a = prep(cut(load(off), 0.2, 3.0), -16.0)
    b = prep(cut(load(on), 0.2, 3.0), -16.0)
    write(OUT / "07a_bacf_off.wav", a)
    write(OUT / "07b_bacf_on.wav", b)
    write(OUT / "07_bacf_octave_ab.wav",
          prep(np.concatenate([a, silence(0.4), b, silence(0.4)], axis=0), -14.0, -1.0))

    # --- 50/50 phase: 3B vs 3C ------------------------------------------
    print("[phase 50/50]")
    if OLD_CLI.exists():
        lead = inputs["lead"]
        params = {"CORE_WRATH": 0.0, "CORE_PURGE": 0.0, "SYS_MIX": 50.0,
                  "CORE_ENGAGE": 1, "ADV_PICK_BLEND": 0.0,
                  "ADV_COMB_FEEDBACK": 0.0, "ADV_PRE_SAT_DRIVE": 50.0}
        p3b = TMP / "phase_3b.wav"
        p3c = TMP / "phase_3c.wav"
        run_cli(OLD_CLI, lead, p3b, params)
        run_cli(CLI, lead, p3c, params)
        a = prep(cut(load(p3b), 0.5, 3.0), -16.0)
        b = prep(cut(load(p3c), 0.5, 3.0), -16.0)
        write(OUT / "08a_phase_3b.wav", a)
        write(OUT / "08b_phase_3c.wav", b)
        write(OUT / "08_phase_50_50_ab.wav",
              prep(np.concatenate([a, silence(0.4), b, silence(0.4)], axis=0), -18.0, -1.0))
    else:
        print("  (3B CLI not found, phase A/B skipped)")

    # --- README ----------------------------------------------------------
    readme = """GLITCH KNIGHT 3C — listening examples
=====================================
44.1 kHz / 24-bit / stereo. All montage clips are RMS-matched and peak-limited
to -1 dBFS, so differences are tonal, not level.

00_demo_reel_3c.wav
  Six scenes, each: dry DI -> Glitch Knight wet -> amp/cab proxy.
  01 SCREAM +24     pitch accuracy, less warble, tight comb
  02 CYBER          cleaner Hilbert images, less ultrasonic "sand"
  03 SHARD          punchier packet delay, less alias
  04 IMD drone      tighter sub, clearer pick articulation
  05 FORGE          even brightness across E1-E4, metallic dispersion
  06 VEIL           smoother lo-fi, less harsh dropouts

00_ab_3b_vs_3c_reamped.wav
  For each scene: 3B reamped (first) -> 3C reamped (second).
  Listen for: 3C has less HF fizz, a tighter sub, a cleaner octave and a
  more even FORGE decay. The amp proxy is a fixed 4x waveshaper + synthetic
  4x12 IR, not a NAM/real amp.

07_bacf_octave_ab.wav
  SCREAM +12 on a sustained E2 (82.4 Hz):
  A = fixed 60 ms window (3B geometry), B = BACF-SOLA.
  3C drops the mean delay from ~45 ms to ~18 ms and removes the 32 Hz warble.

08_phase_50_50_ab.wav
  Bright DI, SYS_MIX 50%, PRE_SAT drive 50%:
  A = 3B (audible comb around 5 kHz), B = 3C (phase-matched dry branch).
  The 3C version should keep the pick attack and HF density.

Individual files: scene_XX_dry / scene_XX_wet / scene_XX_reamped.
"""
    (OUT / "README.txt").write_text(readme)
    print("done:", OUT)


if __name__ == "__main__":
    main()
