#!/usr/bin/env python3
"""Amp-in-the-Loop proxy for blind DSP verification (Iteration 1B).

Pipeline: pre-HPF/mid-push -> 4x oversampled asymmetric cascaded waveshaper
(Zero-Point Law) -> FFT convolution with a deterministic synthetic 4x12 IR ->
level calibration. Produces <out>.wav plus JSON metrics.

Usage:
  reamp_proxy.py --in wet_di.wav --out reamped.wav [--json metrics.json]
                 [--ir data/test_inputs/ir_4x12_synthetic.wav]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
EPS = 1e-12
DB_FLOOR = -120.0


def db(x: float) -> float:
    return float(20.0 * np.log10(max(float(x), EPS)))


def generate_ir(sr: int, path: Path | None = None) -> np.ndarray:
    """Deterministic synthetic 4x12 metal cab IR, resampled to sr."""
    rng = np.random.default_rng(20261205)
    n = int(round(0.55 * sr))
    t = np.arange(n) / sr
    ir = np.zeros(n, dtype=np.float64)

    # Direct + early reflections.
    for delay, gain in ((0.0000, 1.00), (0.0030, 0.60), (0.0060, -0.45),
                        (0.0110, 0.35), (0.0170, -0.25), (0.0230, 0.20),
                        (0.0310, -0.15), (0.0430, 0.11)):
        idx = int(round(delay * sr))
        if idx < n:
            ir[idx] += gain

    # Diffuse tail with cabinet resonances.
    tail = rng.standard_normal(n) * np.exp(-t / 0.11) * 0.12
    sos = signal.butter(2, [70.0, min(7500.0, sr * 0.45)], btype="band", fs=sr, output="sos")
    tail = signal.sosfilt(sos, tail)
    for f, g in ((90.0, 0.09), (180.0, 0.06), (400.0, 0.05), (820.0, 0.03)):
        tail += g * np.sin(2 * np.pi * f * t) * np.exp(-t / 0.16)
    ir += tail

    ir[0] += 0.35  # keep a strong direct component
    ir = signal.sosfilt(signal.butter(2, 55.0, btype="high", fs=sr, output="sos"), ir)
    ir /= np.sqrt(np.sum(ir ** 2)) + EPS
    ir *= 0.9

    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(path), ir.astype(np.float32), sr, subtype="PCM_24")
    return ir


def _shape(x: np.ndarray, gain: float, bias: float) -> np.ndarray:
    # Asymmetric cascaded shaper with exact Zero-Point Law.
    y = np.tanh(gain * (x + 0.25 * bias) + bias) - np.tanh(bias)
    y2 = np.tanh(0.7 * y + 0.1) - np.tanh(0.1)
    return 0.75 * y + 0.25 * y2


def _sos(freqs, btype, sr, order=2):
    if np.isscalar(freqs):
        return signal.butter(order, freqs, btype=btype, fs=sr, output="sos")
    return signal.butter(order, freqs, btype=btype, fs=sr, output="sos")


def amp_proxy(x: np.ndarray, sr: int, ir: np.ndarray) -> np.ndarray:
    """Fixed high-gain amp + cab proxy for a single channel."""
    # Pre-HPF + mid push.
    y = signal.sosfilt(_sos(80.0, "high", sr), x)
    peak = signal.iirpeak(1200.0, 1.0, fs=sr)
    y = signal.sosfilt(signal.tf2sos(*peak), y) * 1.0
    y = y + 0.35 * signal.sosfilt(_sos([700.0, 2400.0], "band", sr), y)

    # 4x oversampled asymmetric high-gain cascade.
    up = 4
    yu = signal.resample_poly(y, up, 1)
    drive = 10 ** (22.0 / 20.0)
    shaped = _shape(yu * drive, 2.2, 0.35)
    shaped += 0.5 * _shape(yu * drive * 0.5, 1.2, -0.25)
    shaped = signal.sosfilt(_sos(120.0, "high", sr * up), shaped)
    y = signal.resample_poly(shaped, 1, up)
    y = y[: x.size]
    if y.size < x.size:
        y = np.pad(y, (0, x.size - y.size))

    # Cabinet convolution, trim to input length.
    cab = signal.fftconvolve(y, ir, mode="full")[: x.size]
    cab = signal.sosfilt(_sos(45.0, "high", sr), cab)

    # Level calibration: RMS -14 dBFS, peak ceiling -1 dBFS.
    rms = np.sqrt(np.mean(cab ** 2) + EPS)
    cab *= 10 ** ((-14.0 - db(rms)) / 20.0)
    pk = float(np.max(np.abs(cab)) + EPS)
    if pk > 0.891:
        cab *= 0.891 / pk
    return cab


def analyze(x: np.ndarray, sr: int) -> dict:
    mono = x if x.ndim == 1 else x.mean(axis=1)
    peak = float(np.max(np.abs(mono)) + EPS)
    rms = float(np.sqrt(np.mean(mono ** 2) + EPS))
    f, p = signal.welch(mono, fs=sr, nperseg=min(8192, mono.size))
    total = float(np.trapezoid(p, f)) + EPS
    sub = float(np.trapezoid(p[f < 120.0], f[f < 120.0])) if np.any(f < 120.0) else 0.0
    alias = float(np.trapezoid(p[f > 8000.0], f[f > 8000.0])) if np.any(f > 8000.0) else 0.0
    centroid = float(np.sum(f * p) / (np.sum(p) + EPS))
    return {
        "peak_dbfs": round(db(peak), 3),
        "rms_dbfs": round(db(rms), 3),
        "crest_factor_db": round(db(peak) - db(rms), 3),
        "sub_mud_lt120_ratio": round(sub / total, 6),
        "alias_gt8k_ratio": round(alias / total, 6),
        "spectral_centroid_hz": round(centroid, 2),
    }


def reamp_file(in_path: Path, out_path: Path, ir_path: Path | None = None) -> dict:
    data, sr = sf.read(str(in_path), always_2d=True, dtype="float64")
    if ir_path is None:
        ir_path = ROOT / "data" / "test_inputs" / "ir_4x12_synthetic.wav"
    ir = generate_ir(int(sr), ir_path)

    out = np.empty_like(data)
    for ch in range(data.shape[1]):
        out[:, ch] = amp_proxy(data[:, ch], int(sr), ir)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), out.astype(np.float32), int(sr), subtype="PCM_24")

    return {
        "input": in_path.name,
        "output": str(out_path.relative_to(ROOT)) if out_path.is_relative_to(ROOT) else str(out_path),
        "sample_rate": int(sr),
        "channels": int(data.shape[1]),
        "duration_s": round(data.shape[0] / sr, 3),
        "input_metrics": analyze(data, int(sr)),
        "reamped_metrics": analyze(out, int(sr)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", required=True)
    ap.add_argument("--json", dest="json", default="")
    ap.add_argument("--ir", dest="ir", default="")
    args = ap.parse_args()

    in_path = Path(args.inp)
    out_path = Path(args.out)
    ir_path = Path(args.ir) if args.ir else None
    result = reamp_file(in_path, out_path, ir_path)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.json:
        Path(args.json).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
