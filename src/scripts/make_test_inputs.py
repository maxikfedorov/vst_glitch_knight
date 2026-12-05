#!/usr/bin/env python3
"""Build deterministic test inputs for Glitch Knight validation (Iteration 1B)."""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "user" / "samples"
OUT = ROOT / "data" / "test_inputs"
SR = 44100


def write(name: str, data: np.ndarray) -> Path:
    path = OUT / name
    sf.write(str(path), data, SR, subtype="PCM_24")
    return path


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    for wav in sorted(SRC.glob("*.wav")):
        dst = OUT / wav.name
        if not dst.exists() or dst.stat().st_size != wav.stat().st_size:
            shutil.copy2(wav, dst)

    n = SR * 2
    t = np.arange(n) / SR

    delta = np.zeros(n, dtype=np.float64)
    delta[SR // 2] = 0.5
    write("probe_delta.wav", delta)

    for freq in (110.0, 440.0, 7000.0):
        write(f"probe_sine_{int(freq)}.wav", 0.5 * np.sin(2 * np.pi * freq * t))

    # Log sweep 20 Hz -> 20 kHz over 5 s.
    sweep_n = SR * 5
    ts = np.arange(sweep_n) / SR
    f0, f1, T = 20.0, 20000.0, 5.0
    k = np.log(f1 / f0) / T
    phase = 2 * np.pi * f0 * (np.exp(k * ts) - 1.0) / k
    write("probe_sweep_20_20k.wav", 0.5 * np.sin(phase))

    write("probe_silence_2s.wav", np.zeros(n, dtype=np.float64))

    # Short stereo-decorrelated probe (different freqs/phases per channel).
    st_n = SR * 3
    tst = np.arange(st_n) / SR
    left = 0.4 * np.sin(2 * np.pi * 220.0 * tst) + 0.2 * np.sin(2 * np.pi * 440.0 * tst + 0.3)
    right = 0.4 * np.sin(2 * np.pi * 330.0 * tst + 1.1) + 0.2 * np.sin(2 * np.pi * 660.0 * tst)
    write("probe_stereo_decorrelated.wav", np.column_stack([left, right]))

    print(f"test inputs ready in {OUT}")


if __name__ == "__main__":
    main()
