#!/usr/bin/env python3
"""Plot Amp-in-the-Loop proxy smoke check: wet vs reamped."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "reports" / "iter_1B_plots"
DATA = ROOT / "data" / "iter_1B"
EPS = 1e-12

PAIRS = [
    ("di_chug_dropE", "wet_di_chug_dropE.wav", "reamped_di_chug_dropE.wav",
     "reamp_di_chug_dropE.json"),
    ("di_lead_plus24", "wet_di_lead_plus24.wav", "reamped_di_lead_plus24.wav",
     "reamp_di_lead_plus24.json"),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(len(PAIRS), 3, figsize=(18, 4.6 * len(PAIRS)))

    for row, (title, wet_name, re_name, json_name) in enumerate(PAIRS):
        wet, sr = sf.read(str(DATA / wet_name), always_2d=True, dtype="float64")
        re, _ = sf.read(str(DATA / re_name), always_2d=True, dtype="float64")
        wet_m, re_m = wet.mean(axis=1), re.mean(axis=1)
        t = np.arange(wet_m.size) / sr

        ax = axes[row, 0]
        step = max(1, wet_m.size // 60000)
        ax.plot(t[::step], wet_m[::step] / (np.max(np.abs(wet_m)) + EPS),
                lw=0.4, color="#4fb3d9", label="wet DI")
        ax.plot(t[::step], re_m[::step] / (np.max(np.abs(re_m)) + EPS),
                lw=0.4, color="#d9b24a", alpha=0.8, label="reamped")
        ax.set_title(f"{title}: waveform (normalized)", fontsize=10)
        ax.set_xlabel("time (s)")
        ax.set_ylim(-1.05, 1.05)
        ax.legend(fontsize=8, loc="upper right")
        ax.grid(alpha=0.25)

        ax = axes[row, 1]
        for sig, color, label in ((wet_m, "#4fb3d9", "wet DI"), (re_m, "#d9b24a", "reamped")):
            f, p = signal.welch(sig, fs=sr, nperseg=8192)
            ax.semilogx(f[1:], 10 * np.log10(np.maximum(p[1:], EPS)), lw=1.0,
                        color=color, label=label)
        meta = json.loads((DATA / json_name).read_text())
        rm = meta["reamped_metrics"]
        ax.set_title(f"avg spectrum | crest {rm['crest_factor_db']:.1f} dB | "
                     f"centroid {rm['spectral_centroid_hz']:.0f} Hz", fontsize=10)
        ax.set_xlim(20, sr / 2)
        ax.set_xlabel("Hz")
        ax.set_ylabel("dB/Hz")
        ax.legend(fontsize=8)
        ax.grid(alpha=0.25, which="both")

        ax = axes[row, 2]
        f, tt, sxx = signal.spectrogram(re_m, fs=sr, nperseg=2048, noverlap=1536)
        sdb = 10 * np.log10(np.maximum(sxx, EPS))
        ax.pcolormesh(tt, f, sdb, shading="auto", cmap="magma",
                      vmin=np.percentile(sdb, 5), vmax=np.percentile(sdb, 99.5))
        ax.set_yscale("symlog", linthresh=100)
        ax.set_ylim(20, sr / 2)
        ax.set_title("reamped spectrogram (log freq)", fontsize=10)
        ax.set_xlabel("time (s)")
        ax.set_ylabel("Hz")

    fig.suptitle("GLITCH KNIGHT - AMP-IN-THE-LOOP PROXY SMOKE CHECK (Iteration 1B)",
                 fontsize=15, y=0.999)
    fig.tight_layout(rect=[0, 0, 1, 0.985])
    path = OUT / "reamp_proxy_check.png"
    fig.savefig(path, dpi=110)
    plt.close(fig)
    print(path)


if __name__ == "__main__":
    main()
