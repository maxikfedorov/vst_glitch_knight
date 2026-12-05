#!/usr/bin/env python3
"""Numerical audio audit of reference DI samples for Glitch Knight (Iteration 1A).

Strictly numeric (numpy/scipy/soundfile). Produces:
  docs/reports/iter_1A_plots/samples_eda.json
  docs/reports/iter_1A_plots/samples_eda_dashboard.png
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "user" / "samples"
OUT = ROOT / "docs" / "reports" / "iter_1A_plots"
OUT.mkdir(parents=True, exist_ok=True)

EPS = 1e-12
DB_FLOOR = -200.0


def db(x: float | np.ndarray) -> float | np.ndarray:
    return 20.0 * np.log10(np.maximum(np.asarray(x, dtype=np.float64), EPS))


def frame_rms_db(x: np.ndarray, sr: int, win_s: float = 0.05, hop_s: float = 0.01) -> np.ndarray:
    win = max(1, int(win_s * sr))
    hop = max(1, int(hop_s * sr))
    if x.size < win:
        return np.array([float(db(np.sqrt(np.mean(x ** 2) + EPS)))])
    n = 1 + (x.size - win) // hop
    out = np.empty(n, dtype=np.float64)
    for i in range(n):
        seg = x[i * hop:i * hop + win]
        out[i] = db(np.sqrt(np.mean(seg ** 2)))
    return out


def one_pole_env(x: np.ndarray, sr: int, tau_s: float) -> np.ndarray:
    a = float(np.exp(-1.0 / max(1.0, tau_s * sr)))
    # causal one-pole low-pass on rectified signal
    y = np.empty_like(x, dtype=np.float64)
    acc = 0.0
    for i in range(x.size):
        acc = a * acc + (1.0 - a) * abs(x[i])
        y[i] = acc
    return y


def band_power(f: np.ndarray, p: np.ndarray, lo: float, hi: float) -> float:
    m = (f >= lo) & (f < hi)
    if not np.any(m):
        return 0.0
    return float(np.trapezoid(p[m], f[m]))


def hum_ratio(f: np.ndarray, p: np.ndarray, center: float, half: float = 2.0) -> float:
    """Power at mains harmonic vs local reference band, in dB."""
    near = band_power(f, p, center - half, center + half)
    ref = band_power(f, p, 40.0, 165.0) - band_power(f, p, center - half, center + half)
    ref_width = 125.0 - 2 * half
    near_density = near / (2 * half)
    ref_density = ref / max(ref_width, 1.0)
    return float(10.0 * np.log10(max(near_density, EPS) / max(ref_density, EPS)))


def analyze(path: Path) -> dict:
    info = sf.info(str(path))
    data, sr = sf.read(str(path), always_2d=True, dtype="float64")
    frames, channels = data.shape
    dur = frames / sr
    mono = data.mean(axis=1)

    nan_inf = bool(not np.all(np.isfinite(data)))
    absall = np.abs(data)
    peak = float(absall.max()) if absall.size else 0.0
    peak_db = float(db(peak))
    rms = float(np.sqrt(np.mean(data ** 2) + EPS))
    rms_db = float(db(rms))
    crest_db = peak_db - rms_db
    dc = data.mean(axis=0)
    dc_db = float(db(np.max(np.abs(dc))))
    clipped = float((absall >= 0.999).mean())
    denorm = float((absall < 1e-30).mean())

    env = frame_rms_db(mono, sr)
    noise_floor_db = float(np.percentile(env, 10))
    # quietest 1-second RMS: closer to the real inter-note noise floor on sustained material
    win1 = int(1.0 * sr)
    if mono.size >= win1:
        n1 = mono.size // win1
        rms1 = np.array([np.sqrt(np.mean(mono[i * win1:(i + 1) * win1] ** 2) + EPS)
                         for i in range(n1)])
        min_1s_rms_db = float(db(rms1.min()))
    else:
        min_1s_rms_db = float(db(np.sqrt(np.mean(mono ** 2) + EPS)))

    # Spectrum via Welch (mono mix)
    nperseg = min(8192, frames)
    f, p = signal.welch(mono, fs=sr, nperseg=nperseg, noverlap=nperseg // 2)
    total = float(np.trapezoid(p, f)) + EPS
    bands = {
        "sub_lt80": band_power(f, p, 0, 80) / total,
        "low_80_250": band_power(f, p, 80, 250) / total,
        "mid_250_1500": band_power(f, p, 250, 1500) / total,
        "high_1500_4000": band_power(f, p, 1500, 4000) / total,
        "air_gt4000": band_power(f, p, 4000, sr / 2) / total,
    }
    centroid = float(np.sum(f * p) / (np.sum(p) + EPS))

    fast = one_pole_env(mono, sr, 0.005)
    slow = one_pole_env(mono, sr, 0.080)
    delta_db = db(fast + EPS) - db(slow + EPS)
    transient_peak = float(np.percentile(delta_db, 99.9))
    transient_p99 = float(np.percentile(delta_db, 99.0))

    stereo_corr = None
    dual_mono = None
    max_channel_diff = None
    if channels >= 2:
        a, b = data[:, 0], data[:, 1]
        denom = np.std(a) * np.std(b)
        stereo_corr = float(np.corrcoef(a, b)[0, 1]) if denom > EPS else None
        max_channel_diff = float(np.max(np.abs(a - b)))
        dual_mono = bool(max_channel_diff == 0.0)
        stereo_peak = [float(db(np.abs(data[:, c]).max())) for c in range(channels)]
    else:
        stereo_peak = [peak_db]

    hum = {f"{c}Hz": round(hum_ratio(f, p, c), 2) for c in (50.0, 100.0, 150.0)}

    return {
        "filename": path.name,
        "sample_rate": int(sr),
        "channels": int(channels),
        "subtype": info.subtype,
        "format": info.format,
        "frames": int(frames),
        "duration_s": round(float(dur), 4),
        "file_bytes": path.stat().st_size,
        "nan_or_inf": nan_inf,
        "peak_dbfs": round(peak_db, 3),
        "rms_dbfs": round(rms_db, 3),
        "crest_factor_db": round(crest_db, 3),
        "dc_offset_dbfs": round(dc_db, 3),
        "clipped_frac_ge_0_999": round(clipped, 8),
        "denormal_frac": round(denorm, 8),
        "noise_floor_db": round(noise_floor_db, 3),
        "min_1s_rms_db": round(min_1s_rms_db, 3),
        "spectral_centroid_hz": round(centroid, 2),
        "band_energy_fraction": {k: round(float(v), 5) for k, v in bands.items()},
        "transient_delta_peak_db": round(transient_peak, 3),
        "transient_delta_p99_db": round(transient_p99, 3),
        "mains_hum_rel_db": hum,
        "mains_hum_suspect": bool(max(hum.values()) > 6.0),
        "stereo_correlation": None if stereo_corr is None else round(stereo_corr, 4),
        "dual_mono": dual_mono,
        "max_channel_diff": None if max_channel_diff is None else round(max_channel_diff, 9),
        "channel_peak_dbfs": [round(v, 3) for v in stereo_peak],
    }


def plot_dashboard(results: list[dict], paths: list[Path]) -> Path:
    n = len(results)
    fig, axes = plt.subplots(n, 3, figsize=(19, 4.3 * n))
    if n == 1:
        axes = np.array([axes])
    for row, (rec, path) in enumerate(zip(results, paths)):
        data, sr = sf.read(str(path), always_2d=True, dtype="float64")
        mono = data.mean(axis=1)
        t = np.arange(mono.size) / sr

        ax = axes[row, 0]
        step = max(1, mono.size // 60000)
        ax.plot(t[::step], mono[::step], lw=0.4, color="#d9b24a")
        ax.set_xlim(0, t[-1] if t.size else 1)
        ax.set_ylim(-1.05, 1.05)
        ax.set_title(f'{rec["filename"]}  |  peak {rec["peak_dbfs"]:.1f} dBFS  '
                     f'RMS {rec["rms_dbfs"]:.1f} dBFS', fontsize=10)
        ax.set_xlabel("time (s)")
        ax.set_ylabel("amp")
        ax.grid(alpha=0.25)

        ax = axes[row, 1]
        nperseg = 2048
        f, tt, Sxx = signal.spectrogram(mono, fs=sr, nperseg=nperseg, noverlap=nperseg * 3 // 4)
        Sdb = 10 * np.log10(np.maximum(Sxx, EPS))
        ax.pcolormesh(tt, f, Sdb, shading="auto", cmap="magma",
                      vmin=np.percentile(Sdb, 5), vmax=np.percentile(Sdb, 99.5))
        ax.set_yscale("symlog", linthresh=100)
        ax.set_ylim(20, sr / 2)
        ax.set_title("log-frequency spectrogram", fontsize=10)
        ax.set_xlabel("time (s)")
        ax.set_ylabel("Hz")

        ax = axes[row, 2]
        nperseg = min(8192, mono.size)
        f, p = signal.welch(mono, fs=sr, nperseg=nperseg)
        ax.semilogx(f[1:], 10 * np.log10(np.maximum(p[1:], EPS)), color="#4fb3d9", lw=1.0)
        ax.set_xlim(20, sr / 2)
        ax.set_title(f'centroid {rec["spectral_centroid_hz"]:.0f} Hz | '
                     f'floor {rec["noise_floor_db"]:.0f} dB', fontsize=10)
        ax.set_xlabel("Hz")
        ax.set_ylabel("dB/Hz")
        ax.grid(alpha=0.25, which="both")

    fig.suptitle("GLITCH KNIGHT - DI SAMPLES EDA DASHBOARD (Iteration 1A)", fontsize=15, y=0.999)
    fig.tight_layout(rect=[0, 0, 1, 0.985])
    path = OUT / "samples_eda_dashboard.png"
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def main() -> None:
    wavs = sorted(SAMPLES.glob("*.wav"))
    results = [analyze(p) for p in wavs]
    dash = plot_dashboard(results, wavs)

    ir_candidates = []
    for p in wavs:
        info = sf.info(str(p))
        if info.frames / info.samplerate < 2.0:
            ir_candidates.append(p.name)

    payload = {
        "generated_by": "src/scripts/eda_samples.py",
        "samples_dir": str(SAMPLES),
        "count": len(results),
        "dashboard": str(dash.relative_to(ROOT)),
        "records": results,
        "impulse_response_files": ir_candidates,
        "ir_available": bool(ir_candidates),
        "ir_note": ("No user .wav IR found in user/samples; a synthetic 4x12 IR "
                    "must be generated for the Amp-in-the-Loop stand in 1B."
                    if not ir_candidates else "User IR candidate(s) found."),
        "all_finite": bool(all(not r["nan_or_inf"] for r in results)),
    }
    out_json = OUT / "samples_eda.json"
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    print(json.dumps({
        "samples": len(results),
        "dashboard": str(dash),
        "json": str(out_json),
        "ir_available": payload["ir_available"],
        "summary": [{k: r[k] for k in ("filename", "sample_rate", "channels", "duration_s",
                                        "peak_dbfs", "rms_dbfs", "crest_factor_db",
                                        "noise_floor_db", "transient_delta_peak_db")}
                    for r in results],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
