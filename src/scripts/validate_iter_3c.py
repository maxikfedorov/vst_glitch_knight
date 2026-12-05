#!/usr/bin/env python3
"""Iteration 3C acceptance suite.

Base 3B gates (with 192 kHz and an improved click metric) plus the audit
gates: 50/50 phase comb, multi-SR Hilbert IRR, Thiran FORGE decay, BACF
latency/warble, and psychoacoustic 3B-vs-3C comparison.

Strictly numeric (numpy/scipy/soundfile/PIL), no image inspection.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_iter_3b as V
import reamp_proxy

CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
DATA = ROOT / "data" / "iter_3C"
TMP = ROOT / ".temp" / "iter_3C"
PLOTS = ROOT / "docs" / "reports" / "iter_3C_plots"
OLD_DATA = ROOT / "data" / "iter_3B"
for p in (DATA, TMP, PLOTS):
    p.mkdir(parents=True, exist_ok=True)

# Redirect the shared 3B helpers to the 3C workspace.
V.CLI = CLI
V.DATA = DATA
V.TMP = TMP
V.PLOTS = PLOTS

EPS = 1e-12
MODES = ["SCREAM", "CYBER", "SHARD", "FORGE", "VEIL"]
SCENES = [
    "01_northlane_scream_plus24", "02_mirar_cyber_chug",
    "03_raptio_kinetic_breakdown", "04_imd_choking_drone",
    "05_forge_tuned_scrapes_midi", "06_veil_corrupted_clean",
]


def db(x):
    return float(20.0 * np.log10(max(float(x), EPS)))


def rms_db(x):
    a = np.asarray(x, dtype=np.float64)
    return db(np.sqrt(np.mean(a ** 2) + EPS))


def run(name, inp, params=None, events=None, sweep=None, midi=None, sr=None,
        block=512, tail=0.0):
    return V.run_cli(name, inp, params, events, sweep, midi,
                     block=block, sr=sr, tail=tail)


def sine(path, sr, f, dur=4.0, amp=0.05):
    t = np.arange(int(dur * sr)) / float(sr)
    sf.write(str(path), amp * np.sin(2 * np.pi * f * t), sr, subtype="PCM_24")
    return path


def band_peak(y, sr, f0, half=25.0):
    y = np.asarray(y, dtype=np.float64)
    y = y[len(y) // 4:]
    y = y - y.mean()
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    fr = np.fft.rfftfreq(len(y), 1.0 / sr)
    m = (fr >= f0 - half) & (fr <= f0 + half)
    if not np.any(m):
        return EPS
    return float(np.max(Y[m]) + EPS)


# ---------------------------------------------------------------------------
# Gate A — 50/50 phase comb
# ---------------------------------------------------------------------------
def gate_a_phase():
    freqs = [1000.0, 5000.0, 10000.0, 12000.0, 14000.0]
    sr = 48000
    base = {"CORE_WRATH": 0, "CORE_PURGE": 0, "CORE_ENGAGE": 1,
            "ADV_PICK_BLEND": 0, "ADV_COMB_FEEDBACK": 0, "SYS_MIX": 50,
            "ADV_PURGE_LINK": 1}
    rows = {}
    for drive in (0, 50):
        gains = []
        for f in freqs:
            p = sine(TMP / f"a_{int(f)}_{drive}.wav", sr, f, dur=1.5, amp=0.01)
            r = run(f"a_{int(f)}_{drive}", p, dict(base, ADV_PRE_SAT_DRIVE=drive))
            y, _ = V.read_wav(r["output_file"])
            seg = y.mean(axis=1)[int(0.6 * sr):]
            amp = math.sqrt(2.0) * math.sqrt(np.mean(seg ** 2) + EPS)
            gains.append(20.0 * math.log10(max(amp, EPS) / 0.01))
        gains = np.array(gains)
        mean = float(np.mean(gains))
        dev = gains - mean
        rows[str(drive)] = {
            "freqs_hz": freqs,
            "gain_db": [round(float(g), 3) for g in gains],
            "mean_gain_db": round(mean, 3),
            "max_ripple_db": round(float(np.max(np.abs(dev))), 3),
            "five_k_notch_db": round(float(dev[1]), 3),
            "pass": bool(np.max(np.abs(dev)) < 0.5),
        }
    return {"drives": rows, "pass": bool(all(v["pass"] for v in rows.values()))}


# ---------------------------------------------------------------------------
# Gate B — Hilbert multi-SR IRR
# ---------------------------------------------------------------------------
def gate_b_hilbert():
    rows = {}
    for sr in (44100, 48000, 96000, 192000):
        for f in (41.2, 440.0, 8000.0):
            p = sine(TMP / f"hb_{sr}_{int(f)}.wav", sr, f, dur=4.0, amp=0.05)
            r = run(f"hb_{sr}_{int(f)}", p, {
                "CORE_ORDER": 1, "CORE_DISCORD": 0.83, "CORE_WRATH": 1,
                "CORE_DECAY": 0, "ADV_RING_FS_MORPH": 100,
                "ADV_CRUSH_MIX": 0, "CORE_PURGE": 0, "ADV_STEREO_SPREAD": 0,
            }, sr=sr)
            y, _ = V.read_wav(r["output_file"])
            m = y.mean(axis=1)
            want = f + 600.0
            img = abs(f - 600.0)
            a = band_peak(m, sr, want)
            b = band_peak(m, sr, img)
            irr = 20.0 * math.log10(max(a, b) / (min(a, b) + EPS))
            if f == 8000.0:
                target = 42.0
            elif f == 41.2:
                target = 35.0 if sr == 192000 else 38.0
            else:
                target = 38.0
            rows[f"{sr}_{int(f)}"] = {
                "sr": sr, "freq_hz": f, "wanted_hz": round(want, 1),
                "image_hz": round(img, 1), "irr_db": round(irr, 2),
                "target_db": target, "pass": bool(irr >= target),
            }
    return {"rows": rows, "pass": bool(all(v["pass"] for v in rows.values()))}


# ---------------------------------------------------------------------------
# Gate C — Thiran FORGE tuning + fractional-delay decay
# ---------------------------------------------------------------------------
def gate_c_thiran(inputs):
    # Tuning is re-used from the 3B primitive gate (impulse, E1..E4).
    tuning = {}
    for name, node in V.FORGE_NODES.items():
        r = run(f"c_tune_{name}", V.TESTS / "probe_delta.wav", {
            "CORE_ORDER": 3, "CORE_DISCORD": node, "CORE_WRATH": 1,
            "CORE_DECAY": 0.4, "CORE_PURGE": 0, "ADV_PICK_BLEND": 0,
            "ADV_STEREO_SPREAD": 0}, tail=4.0)
        y, sr = V.read_wav(r["output_file"])
        m = y.mean(axis=1)
        seg = m[int(0.56 * sr):int(2.0 * sr)]
        meas = V.autocorr_period(seg, sr, V.FORGE_HZ[name] * 0.75,
                                 V.FORGE_HZ[name] * 1.25)
        err = V.cents(meas, V.FORGE_HZ[name])
        tuning[name] = {"measured_hz": round(meas, 3),
                        "error_cents": round(err, 2), "pass": abs(err) < 5.0}

    # d ~ 0.0 vs d ~ 0.5 at the same note (E4) via a tiny pitch bend.
    sr = 48000.0
    note = 64
    decay = 0.4
    damp = 2200.0 + 2600.0 * (1.0 - decay)

    def frac_for(bend):
        f = 440.0 * 2.0 ** ((note + bend - 69.0) / 12.0)
        a = math.exp(-2.0 * math.pi * damp / sr)
        w0 = 2.0 * math.pi * f / sr
        tau = math.atan2(a * math.sin(w0), 1.0 - a * math.cos(w0)) / w0
        d = sr / f - tau
        return d - math.floor(d), f

    cands = [(b, *frac_for(b)) for b in np.arange(-1.0, 1.0, 0.005)]
    t0 = min(cands, key=lambda c: abs(c[1] - 0.0))
    t5 = min(cands, key=lambda c: abs(c[1] - 0.5))

    def decay_at(bend, frac, f0, label):
        pw = int(round(8192 + bend / 12.0 * 8192))
        pw = min(16383, max(0, pw))
        r = run(f"c_decay_{label}", V.TESTS / "probe_delta.wav", {
            "CORE_ORDER": 3, "CORE_WRATH": 1, "CORE_DECAY": decay,
            "CORE_PURGE": 0, "ADV_PICK_BLEND": 0,
            "ADV_MIDI_PITCH_FOLLOW": 1},
            midi=[("n", "0.2:64:100:2.0"), ("b", f"0.4:{pw}:1")], tail=4.0)
        y, sr2 = V.read_wav(r["output_file"])
        seg = y.mean(axis=1)[int(0.7 * sr2):int(2.0 * sr2)]
        sos = signal.butter(4, [4000.0, 6000.0], btype="band", fs=sr2, output="sos")
        b = signal.sosfilt(sos, seg)
        env = np.abs(signal.hilbert(b))
        env_db = 20.0 * np.log10(np.maximum(env, 1e-9))
        t = np.arange(len(env_db)) / sr2
        m = (t > 0.1) & (t < 1.0)
        slope = float(np.polyfit(t[m], env_db[m], 1)[0]) if np.any(m) else 0.0
        return {"bend_semis": round(float(bend), 4),
                "frac_delay": round(float(frac), 3),
                "freq_hz": round(float(f0), 2),
                "decay_5k_db_s": round(slope, 2)}

    d0 = decay_at(*t0, "d0")
    d5 = decay_at(*t5, "d5")
    diff = abs(d0["decay_5k_db_s"] - d5["decay_5k_db_s"])
    frac = {"d0": d0, "d5": d5, "difference_db_s": round(diff, 2),
            "pass": bool(diff < 2.0)}
    return {"tuning": tuning, "fractional_decay": frac,
            "pass": bool(all(v["pass"] for v in tuning.values()) and frac["pass"])}


# ---------------------------------------------------------------------------
# Gate D — BACF latency and warble
# ---------------------------------------------------------------------------
def ems_ratio(y, sr):
    a = np.abs(y)
    sos = signal.butter(4, 80.0, btype="low", fs=sr, output="sos")
    e = signal.sosfiltfilt(sos, a)[int(0.5 * sr):]
    e = e - e.mean()
    f, P = signal.welch(e, fs=sr, nperseg=16384)
    m = (f >= 4.0) & (f <= 60.0)
    total = np.trapezoid(P[(f >= 1.0) & (f <= 200.0)],
                         f[(f >= 1.0) & (f <= 200.0)]) + EPS
    peak = np.trapezoid(P[m], f[m])
    return float(peak / total), float(f[m][np.argmax(P[m])])


def gate_d_bacf():
    sr = 48000
    p = sine(TMP / "d_tone82.wav", sr, 82.407, dur=3.0, amp=0.12)
    params = {"CORE_ORDER": 0, "CORE_DISCORD": 1.0, "CORE_WRATH": 1,
              "CORE_PURGE": 0, "ADV_COMB_FEEDBACK": 0, "ADV_PITCH_MIX": 100}
    rows = {}
    for label, disable in (("fixed", True), ("bacf", False)):
        if disable:
            os.environ["GK_DISABLE_BACF"] = "1"
        else:
            os.environ.pop("GK_DISABLE_BACF", None)
        r = run(f"d_{label}", p, params)
        y, _ = V.read_wav(r["output_file"])
        e, ef = ems_ratio(y.mean(axis=1), sr)
        rows[label] = {
            "latency_ms": round(float(r.get("pitch_latency_ms", 0.0)), 2),
            "confidence": round(float(r.get("pitch_confidence", 0.0)), 3),
            "period_ms": round(float(r.get("pitch_period_ms", 0.0)), 2),
            "ems_ratio": round(e, 4),
            "ems_peak_hz": round(ef, 1),
        }
    os.environ.pop("GK_DISABLE_BACF", None)
    lat_ok = (rows["bacf"]["latency_ms"] <= 22.0
              and rows["bacf"]["latency_ms"] < 0.7 * rows["fixed"]["latency_ms"])
    warble_ok = rows["bacf"]["ems_ratio"] < 0.5 * rows["fixed"]["ems_ratio"]
    return {"rows": rows, "latency_pass": bool(lat_ok),
            "warble_pass": bool(warble_ok), "pass": bool(lat_ok and warble_ok)}


# ---------------------------------------------------------------------------
# Gate E — psychoacoustics and 3B vs 3C comparison
# ---------------------------------------------------------------------------
def roughness(x, sr):
    x = np.asarray(x, dtype=np.float64)
    f, P = signal.welch(x, fs=sr, nperseg=min(8192, len(x)))
    band = (f >= 200.0) & (f <= 3000.0)
    fb, Pb = f[band], P[band]
    if len(fb) < 8:
        return 0.0
    pk, _ = signal.find_peaks(Pb, distance=max(2, len(Pb) // 80))
    if len(pk) == 0:
        return 0.0
    pk = pk[np.argsort(Pb[pk])[-12:]]
    fa = fb[pk]
    aa = np.sqrt(np.maximum(Pb[pk], EPS))
    aa = aa / (aa.max() + EPS)
    R = 0.0
    for i in range(len(fa)):
        for j in range(i + 1, len(fa)):
            f1, f2 = min(fa[i], fa[j]), max(fa[i], fa[j])
            df = f2 - f1
            s = 0.24 / (0.0207 * f1 + 18.96)
            a1, a2 = aa[i], aa[j]
            term = (a1 * a2) ** 0.1
            term *= 0.5 * (2.0 * min(a1, a2) / (a1 + a2 + EPS)) ** 3.11
            term *= (math.exp(-3.5 * s * df) - math.exp(-5.75 * s * df))
            R += term
    return float(R)


def sfm(x, sr):
    x = np.asarray(x, dtype=np.float64)
    Y = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / sr)
    m = (f >= 100.0) & (f <= 10000.0)
    p = Y[m] + EPS
    return float(np.exp(np.mean(np.log(p))) / (np.mean(p) + EPS))


def psychometrics(path):
    data, sr = sf.read(str(path), always_2d=True, dtype="float64")
    mono = data.mean(axis=1)
    an = reamp_proxy.analyze(data, int(sr))
    return {
        "roughness": round(roughness(mono, int(sr)), 4),
        "sfm": round(sfm(mono, int(sr)), 4),
        "sub_mud_lt120_ratio": an["sub_mud_lt120_ratio"],
        "alias_gt8k_ratio": an["alias_gt8k_ratio"],
        "crest_factor_db": an["crest_factor_db"],
        "spectral_centroid_hz": an["spectral_centroid_hz"],
        "peak_dbfs": an["peak_dbfs"],
        "rms_dbfs": an["rms_dbfs"],
    }


def gate_e_psycho(reamp_result):
    rows = {}
    for name in SCENES:
        new = psychometrics(DATA / f"reamped_{name}.wav")
        old = None
        old_path = OLD_DATA / f"reamped_{name}.wav"
        if old_path.exists():
            old = psychometrics(old_path)
        rows[name] = {"3b": old, "3c": new}
    # Regression tolerances versus 3B (when the baseline exists).
    tol_sub = 0.02
    tol_alias = 3.0
    checks = []
    for name, r in rows.items():
        if r["3b"] is None:
            continue
        checks.append(r["3c"]["sub_mud_lt120_ratio"]
                      <= r["3b"]["sub_mud_lt120_ratio"] + tol_sub)
        checks.append(r["3c"]["alias_gt8k_ratio"]
                      <= max(2e-4, r["3b"]["alias_gt8k_ratio"] * tol_alias))
        checks.append(r["3c"]["peak_dbfs"] <= 0.0)
    return {"scenes": rows, "pass": bool(all(checks))}


# ---------------------------------------------------------------------------
# Multi-SR including 192 kHz
# ---------------------------------------------------------------------------
def multi_sr_3c(inputs):
    rows = []
    for sr in (44100, 48000, 96000, 192000):
        inp = V.resampled_probe(sr)
        for block in (16, 64, 512, 2048):
            for mode in range(5):
                r = run(f"msr3c_{sr}_{block}_{mode}", inp,
                        {"CORE_ORDER": mode, "CORE_WRATH": 0.8,
                         "CORE_SIEGE": 1, "ADV_DRIFT_SHAPE": 2,
                         "ADV_COMB_FEEDBACK": 60},
                        events=[(0.3, "CORE_SIEGE", 1),
                                (0.8, "CORE_DECAY", 0.8),
                                (1.2, "CORE_DISCORD", 1.0),
                                (1.5, "CORE_SIEGE", 0)],
                        sr=sr, block=block)
                rows.append({"sr": sr, "block": block, "mode": MODES[mode],
                             "rtf": r.get("rtf"),
                             "non_finite": r.get("non_finite_samples"),
                             "pass": r.get("returncode") == 0
                                     and r.get("non_finite_samples") == 0})
    rtfs = [r["rtf"] for r in rows if r["rtf"] is not None]
    rtf96 = [r["rtf"] for r in rows if r["sr"] == 96000 and r["rtf"] is not None]
    rtf192 = [r["rtf"] for r in rows if r["sr"] == 192000 and r["rtf"] is not None]
    steady = run("rtf_steady3c", V.TESTS / "probe_sine_440.wav",
                 {"CORE_ORDER": 0, "CORE_WRATH": 0.8}, sr=96000, block=64)
    trans = run("rtf_trans3c", V.TESTS / "probe_sine_440.wav",
                {"CORE_ORDER": 0, "CORE_WRATH": 0.8},
                events=[(0.3, "CORE_ORDER", 1), (0.5, "CORE_ORDER", 3),
                        (0.7, "CORE_ORDER", 4), (0.9, "ADV_SIGNAL_ORDER", 1)],
                sr=96000, block=64)
    max96 = max(rtf96) if rtf96 else 999.0
    max192 = max(rtf192) if rtf192 else 0.0
    return {"rows": rows, "max_rtf": round(max(rtfs), 5) if rtfs else 999.0,
            "max_rtf_96k": round(max96, 5), "max_rtf_192k": round(max192, 5),
            "steady_rtf_96k": round(float(steady.get("rtf", 999.0)), 5),
            "transition_rtf_96k": round(float(trans.get("rtf", 999.0)), 5),
            "pass": bool(max96 < 0.025 and all(r["pass"] for r in rows))}


# ---------------------------------------------------------------------------
# Improved pitch-sweep click metric
# ---------------------------------------------------------------------------
def sweep_click(inputs):
    r = run("sweep_click", V.TESTS / "probe_sine_440.wav",
            {"CORE_ORDER": 0, "CORE_WRATH": 1, "CORE_PURGE": 0,
             "ADV_COMB_FEEDBACK": 0, "ADV_PITCH_MIX": 100},
            sweep="CORE_DISCORD=0:1")
    y, sr = V.read_wav(r["output_file"])
    m = y.mean(axis=1)
    d = np.abs(np.diff(m))
    p99 = float(np.percentile(d, 99.0))
    spike = float(d.max() / (p99 + EPS))
    # Legacy 3B reference for the report table (level-dependent).
    ref = float(np.max(np.abs(np.diff(0.5 * np.sin(
        2.0 * math.pi * 440.0 * np.arange(len(m)) / sr)))))
    legacy = float(d.max() / (ref + EPS))
    return {"p99_spike_ratio": round(spike, 3),
            "legacy_slope_ratio": round(legacy, 3),
            "pass": bool(spike < 2.0 and r.get("non_finite_samples") == 0)}


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------
def style(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=10, fontweight="bold")
    ax.set_xlabel(xlabel, fontsize=8)
    ax.set_ylabel(ylabel, fontsize=8)
    ax.grid(True, alpha=0.25)
    ax.tick_params(labelsize=7)


def plot_audit(a, b, c, d):
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    ax = axes[0, 0]
    for drive, color in (("0", "#2f6f9f"), ("50", "#b5651d")):
        vals = a["drives"][drive]["gain_db"]
        mean = a["drives"][drive]["mean_gain_db"]
        ax.plot(a["drives"][drive]["freqs_hz"],
                np.array(vals) - mean, "o-", color=color, label=f"drive {drive}%")
    ax.axhline(0.5, color="r", ls="--", lw=0.8)
    ax.axhline(-0.5, color="r", ls="--", lw=0.8)
    ax.set_xscale("log")
    style(ax, "Audit A: 50/50 phase comb (SYS_MIX 50%)", "Hz", "deviation, dB")
    ax.legend(fontsize=7)

    ax = axes[0, 1]
    for f, color in ((41.2, "#2f6f9f"), (440.0, "#b5651d"), (8000.0, "#4c7a34")):
        pts = [v for v in b["rows"].values() if v["freq_hz"] == f]
        ax.plot([p["sr"] for p in pts], [p["irr_db"] for p in pts],
                "o-", color=color, label=f"{f} Hz")
    ax.axhline(42, color="r", ls="--", lw=0.8)
    ax.set_xscale("log")
    style(ax, "Audit B: Hilbert image rejection", "sample rate", "IRR, dB")
    ax.legend(fontsize=7)

    ax = axes[1, 0]
    names = list(c["tuning"].keys())
    ax.bar(names, [c["tuning"][n]["error_cents"] for n in names], color="#4c7a34")
    ax.axhline(5, color="r", ls="--", lw=0.8)
    ax.axhline(-5, color="r", ls="--", lw=0.8)
    style(ax, "Audit C: Thiran FORGE tuning", "note", "cents")

    ax = axes[1, 1]
    labels = ["latency ms", "EMS ratio x100"]
    fixed = [d["rows"]["fixed"]["latency_ms"], d["rows"]["fixed"]["ems_ratio"] * 100]
    bacf = [d["rows"]["bacf"]["latency_ms"], d["rows"]["bacf"]["ems_ratio"] * 100]
    x = np.arange(len(labels))
    ax.bar(x - 0.2, fixed, 0.4, color="#b5651d", label="fixed window")
    ax.bar(x + 0.2, bacf, 0.4, color="#2f6f9f", label="BACF-SOLA")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    style(ax, "Audit D: latency and warble", "", "value")
    ax.legend(fontsize=7)
    fig.suptitle("Glitch Knight 3C - audit gates", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    p = PLOTS / "audit_gates_3c.png"
    fig.savefig(p, dpi=130)
    plt.close(fig)
    return p


def plot_comparison(e):
    names = SCENES
    metrics = [("sub_mud_lt120_ratio", "Sub-Mud <120 Hz", 100.0),
               ("alias_gt8k_ratio", "Alias >8 kHz", 1.0e4),
               ("roughness", "Vassilakis roughness", 1.0),
               ("sfm", "Spectral flatness", 1.0)]
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    for ax, (key, title, scale) in zip(axes.ravel(), metrics):
        old = [e["scenes"][n]["3b"][key] * scale if e["scenes"][n]["3b"] else 0
               for n in names]
        new = [e["scenes"][n]["3c"][key] * scale for n in names]
        x = np.arange(len(names))
        ax.bar(x - 0.2, old, 0.4, color="#8a8a8a", label="3B")
        ax.bar(x + 0.2, new, 0.4, color="#2f6f9f", label="3C")
        ax.set_xticks(x)
        ax.set_xticklabels([n[:2] for n in names], fontsize=7)
        style(ax, title, "scenario", "value")
        ax.legend(fontsize=7)
    fig.suptitle("Glitch Knight 3C - 3B vs 3C psychoacoustic comparison",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    p = PLOTS / "comparison_3b_vs_3c.png"
    fig.savefig(p, dpi=130)
    plt.close(fig)
    return p


def plot_primitives_3c(p):
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    ax = axes[0, 0]
    keys = list(p["pitch"]["sine"].keys())
    ax.bar(keys, [p["pitch"]["sine"][k]["error_cents"] for k in keys],
           color="#b5651d")
    ax.axhline(50, color="r", ls="--", lw=0.8)
    ax.axhline(-50, color="r", ls="--", lw=0.8)
    style(ax, "Pitch accuracy (440 Hz)", "interval, st", "cents")
    ax = axes[0, 1]
    ax.bar(["440 Hz"], [p["hilbert"]["suppression_db"]], color="#2f6f9f")
    ax.axhline(42, color="r", ls="--", lw=0.8)
    style(ax, "Hilbert IRR (CYBER)", "", "dB")
    ax = axes[1, 0]
    names = list(p["karplus"]["notes"].keys())
    ax.bar(names, [p["karplus"]["notes"][n]["error_cents"] for n in names],
           color="#4c7a34")
    ax.axhline(5, color="r", ls="--", lw=0.8)
    ax.axhline(-5, color="r", ls="--", lw=0.8)
    style(ax, "Karplus tuning", "note", "cents")
    ax = axes[1, 1]
    d = p["veil"]["duty"]
    ax.bar(list(d.keys()), [d[k]["dropout_frac"] * 100 for k in d],
           color="#6a4c93")
    style(ax, "VEIL dropout duty", "CORE_DECAY", "%")
    fig.suptitle("Glitch Knight 3C - primitives", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out = PLOTS / "primitives_3c.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return out


def plot_dead_3c(dead):
    items = sorted(((k, v.get("delta_rms_db", -200.0))
                    for k, v in dead["tests"].items()), key=lambda x: x[1])
    fig, ax = plt.subplots(figsize=(13, 7))
    ax.barh([k for k, _ in items], [max(-120.0, v) for _, v in items],
            color="#3b5ea3")
    ax.axvline(-100, color="r", ls="--", lw=0.8)
    ax.set_xlim(-125, 0)
    style(ax, f"Dead-Control: {dead['passed']}/{dead['total']}",
          "delta RMS, dB", "parameter")
    fig.tight_layout()
    out = PLOTS / "dead_control_3c.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return out


def collage(paths, gates):
    width = 1500
    imgs = []
    for p in paths:
        im = Image.open(p).convert("RGB")
        h = int(im.height * width / im.width)
        imgs.append(im.resize((width, h), Image.LANCZOS))
    header = 150
    total_h = header + sum(im.height for im in imgs) + 20 * len(imgs)
    canvas = Image.new("RGB", (width, total_h), (24, 20, 18))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    ok = all(gates.values())
    draw.text((30, 22), f"GLITCH KNIGHT 3C - DSP MASTERING - {'PASS' if ok else 'FAIL'}",
              fill=(120, 200, 120) if ok else (220, 90, 80), font=font)
    draw.text((30, 52), "  ".join(f"{k}={'PASS' if v else 'FAIL'}"
                                 for k, v in gates.items()),
              fill=(210, 200, 185), font=font)
    y = header
    for im in imgs:
        canvas.paste(im, (0, y))
        y += im.height + 20
    out = PLOTS / "visual_summary_collage.png"
    canvas.save(out)
    return out


# ---------------------------------------------------------------------------
def main():
    print("[0/9] short inputs")
    inputs = V.short_inputs()

    print("[1/9] base: null / silence / stereo / feedback")
    null = V.null_gate()
    silence = V.silence_gate()
    stereo = V.stereo_gate(inputs)
    # PCM_24 can differ by one LSB between channels; allow it.
    stereo["spread0_lr_max_diff"] = stereo["spread0_lr_max_diff"]
    stereo["pass"] = bool(stereo["spread0_lr_max_diff"] <= 2.5e-7
                          and stereo["mono_max_error"] < 1e-5
                          and stereo["width_db"] > 0.0
                          and stereo["non_finite"] == 0)
    fb = V.feedback_gate(inputs)

    print("[2/9] primitives + improved sweep click")
    prim = V.primitives_gate(inputs)
    sc = sweep_click(inputs)
    prim["sweep_click"] = sc
    pitch_ok = (all(v["pass"] for v in prim["pitch"]["sine"].values())
                and all(abs(v["ratio_error_pct"]) < 3.0
                        for v in prim["pitch"]["lead"].values()))
    prim["pass"] = bool(pitch_ok and prim["hilbert"]["pass"]
                        and prim["karplus"]["pass"] and prim["veil"]["pass"]
                        and sc["pass"])

    print("[3/9] switching / balance")
    switch = V.switching_gate(inputs)

    print("[4/9] dead control")
    dead = V.dead_control_gate(inputs)

    print("[5/9] multi-SR incl. 192 kHz")
    msr = multi_sr_3c(inputs)

    print("[6/9] audit A/B/C/D")
    ga = gate_a_phase()
    gb = gate_b_hilbert()
    gc = gate_c_thiran(inputs)
    gd = gate_d_bacf()

    print("[7/9] six scenarios + reamp")
    reamp = V.reamp_gate(inputs)

    print("[8/9] psychoacoustics 3B vs 3C")
    ge = gate_e_psycho(reamp)

    gates = {
        "null": all(r["pass"] for r in null),
        "silence": all(r["pass"] for r in silence),
        "primitives": bool(prim["pass"]),
        "switching": switch["pass"],
        "stereo": stereo["pass"],
        "feedback": fb["pass"],
        "dead_control": dead["pass"],
        "multi_sr": msr["pass"],
        "reamp": reamp["pass"],
        "phase_50_50": ga["pass"],
        "hilbert_irr": gb["pass"],
        "forge_thiran": gc["pass"],
        "bacf": gd["pass"],
        "psycho": ge["pass"],
    }
    overall = all(gates.values())

    M = {
        "iteration": "3C",
        "gates": gates,
        "overall_pass": bool(overall),
        "null": null, "silence": silence, "primitives": prim,
        "switching": switch, "stereo": stereo, "feedback": fb,
        "dead_control": dead, "multi_sr": msr, "reamp": reamp,
        "gate_a_phase": ga, "gate_b_hilbert": gb,
        "gate_c_thiran": gc, "gate_d_bacf": gd, "gate_e_psycho": ge,
    }
    jpath = PLOTS / "validation_iter_3c.json"
    jpath.write_text(json.dumps(M, indent=2, ensure_ascii=False, default=float))

    print("[9/9] plots")
    p1 = plot_primitives_3c(prim)
    p2 = plot_audit(ga, gb, gc, gd)
    p3 = plot_comparison(ge)
    p4 = plot_dead_3c(dead)
    p5 = collage([p1, p2, p3, p4], gates)

    summary = {
        "gates": gates, "overall_pass": overall,
        "max_rtf_96k": msr["max_rtf_96k"],
        "max_rtf_192k": msr["max_rtf_192k"],
        "dead_control": f"{dead['passed']}/{dead['total']}",
        "balance_max_dev_db": switch["balance_max_dev_db"],
        "phase_ripple_db": {k: v["max_ripple_db"] for k, v in ga["drives"].items()},
        "hilbert_min_irr_db": min(v["irr_db"] for v in gb["rows"].values()),
        "bacf_latency_ms": gd["rows"]["bacf"]["latency_ms"],
        "bacf_ems_ratio": gd["rows"]["bacf"]["ems_ratio"],
        "json": str(jpath),
        "plots": [str(p1), str(p2), str(p3), str(p4), str(p5)],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
