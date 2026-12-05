#!/usr/bin/env python3
"""Iteration 2A — Python DSP foundation prototype & calibration.

Covers Stage 0 (input/gate), DI-Brain, Stage 1 (SIEGE) and Stage 3 (PURGE,
Pick-Tap, Pre-Sat, Safety Limiter). No C++ code is touched in phase A.

Outputs (all numeric):
  docs/reports/iter_2A_plots/di_brain_calibration.png
  docs/reports/iter_2A_plots/siege_temporal_analysis.png
  docs/reports/iter_2A_plots/purge_and_safety_analysis.png
  docs/reports/iter_2A_plots/visual_summary_collage.png
  docs/reports/iter_2A_plots/proto_2a_metrics.json
  data/iter_2A/*.wav (ignored by git)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reamp_proxy

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "data" / "test_inputs"
OUT = ROOT / "docs" / "reports" / "iter_2A_plots"
DATA = ROOT / "data" / "iter_2A"
OUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)

SR = 44100
EPS = 1e-12
DI = ["di_chug_dropE", "di_lead_plus24", "di_scrapes_dead", "di_clean_arpeggio"]


# ---------------------------------------------------------------------------
# numeric helpers
# ---------------------------------------------------------------------------
def db(x):
    return 20.0 * np.log10(np.maximum(np.asarray(x, dtype=np.float64), EPS))


def peak_db(x):
    return float(db(np.max(np.abs(x))))


def rms_db(x):
    return float(db(np.sqrt(np.mean(np.asarray(x) ** 2) + EPS)))


def load(path: Path):
    data, sr = sf.read(str(path), always_2d=True, dtype="float64")
    return data, int(sr)


def mono_of(data):
    return data.mean(axis=1)


def write_wav(name: str, x: np.ndarray, sr: int = SR):
    p = DATA / name
    sf.write(str(p), np.asarray(x, dtype=np.float32), sr, subtype="PCM_24")
    return p


def one_pole_env(x, sr, attack_ms, release_ms):
    """Asymmetric peak envelope follower (vectorised enough via tight loop)."""
    x = np.abs(np.asarray(x, dtype=np.float64))
    a_att = math.exp(-1.0 / max(1.0, attack_ms * 1e-3 * sr))
    a_rel = math.exp(-1.0 / max(1.0, release_ms * 1e-3 * sr))
    env = np.empty_like(x)
    e = 0.0
    for i in range(x.size):
        a = a_att if x[i] > e else a_rel
        e = a * e + (1.0 - a) * x[i]
        env[i] = e
    return env


def dc_blocker(x, sr, fc=20.0):
    sos = signal.butter(1, fc, btype="high", fs=sr, output="sos")
    return signal.sosfilt(sos, x)


def bandpass(x, sr, lo, hi, order=2):
    hi = min(hi, sr * 0.45)
    sos = signal.butter(order, [lo, hi], btype="band", fs=sr, output="sos")
    return signal.sosfilt(sos, x)


# ---------------------------------------------------------------------------
# Stage 0 + DI-Brain
# ---------------------------------------------------------------------------
def stage0(x, sr, trim_db=0.0, gate_enable=False, gate_th_db=-60.0,
           gate_release_ms=80.0):
    y = dc_blocker(x, sr, 20.0) * (10.0 ** (trim_db / 20.0))
    gate_gain = np.ones_like(y)
    if gate_enable:
        env = one_pole_env(y, sr, 0.5, gate_release_ms)
        open_th = 10.0 ** (gate_th_db / 20.0)
        close_th = open_th * 10.0 ** (-6.0 / 20.0)
        g = 0.0
        smooth = math.exp(-1.0 / (0.005 * sr))
        for i in range(y.size):
            target = 1.0 if env[i] >= (close_th if g > 0.5 else open_th) else 0.0
            g = smooth * g + (1.0 - smooth) * target
            gate_gain[i] = g
        y = y * gate_gain
    return y, gate_gain


def di_brain(x, sr, sens=50.0, bpf_lo=150.0, bpf_hi=4000.0,
             attack_ms=5.0, release_ms=100.0):
    analysed = bandpass(x, sr, bpf_lo, bpf_hi)
    fast = one_pole_env(analysed, sr, attack_ms, max(attack_ms, 8.0))
    slow = one_pole_env(analysed, sr, release_ms * 0.4, release_ms)
    fast_db = db(fast)
    slow_db = db(slow)
    delta = fast_db - slow_db

    s = np.clip(sens / 100.0, 0.0, 1.0)
    thr = 5.0 - 3.0 * s                  # 5 dB .. 2 dB
    span = 13.0 - 3.0 * s                # wider -> less sensitive
    strike_raw = np.clip((delta - thr) / span, 0.0, 1.0)
    strike_raw[fast_db < -68.0] = 0.0
    strike = one_pole_env(strike_raw, sr, 1.0, 40.0)

    # Level-independent sustain: reference the slow envelope to its own loud
    # percentile, so a -12 dB input produces the same TAIL curve.
    vocal = slow_db[slow_db > -80.0]
    ref = float(np.percentile(vocal, 95)) if vocal.size else -60.0
    silence_gate = np.clip((slow_db + 65.0) / 12.0, 0.0, 1.0)
    slow_active = np.clip((slow_db - ref + 30.0) / 20.0, 0.0, 1.0) * silence_gate
    # A long strike-hold suppresses TAIL during fast chugs; it decays ~220 ms
    # after the last pick attack, letting sustained notes bloom.
    strike_hold = one_pole_env(strike_raw, sr, 1.0, 220.0)
    sustain_raw = slow_active * np.clip(1.0 - strike_hold, 0.0, 1.0)
    sustain = one_pole_env(sustain_raw, sr, 150.0, 300.0)
    # Fast full-band activity gate: TAIL must fall to 0 inside true pauses,
    # not hang on the 300 ms release tail.
    act_db = db(one_pole_env(x, sr, 2.0, 15.0))
    act_vocal = act_db[act_db > -80.0]
    act_ref = float(np.percentile(act_vocal, 95)) if act_vocal.size else -60.0
    sustain *= np.clip((act_db - act_ref + 25.0) / 15.0, 0.0, 1.0)

    env_raw = one_pole_env(x, sr, 10.0, 120.0)
    env = np.clip((db(env_raw) + 60.0) / 60.0, 0.0, 1.0)
    return {
        "fast_db": fast_db, "slow_db": slow_db, "delta_db": delta,
        "strike": strike, "sustain": sustain, "envelope": env,
    }


# ---------------------------------------------------------------------------
# Stage 1 — SIEGE
# ---------------------------------------------------------------------------
def _lagrange4(buf, pos):
    n = buf.size
    i = int(math.floor(pos))
    f = pos - i
    p0 = buf[(i - 1) % n]
    p1 = buf[i % n]
    p2 = buf[(i + 1) % n]
    p3 = buf[(i + 2) % n]
    c0 = -f * (f - 1.0) * (f - 2.0) / 6.0
    c1 = (f + 1.0) * (f - 1.0) * (f - 2.0) / 2.0
    c2 = -(f + 1.0) * f * (f - 2.0) / 2.0
    c3 = (f + 1.0) * f * (f - 1.0) / 6.0
    return c0 * p0 + c1 * p1 + c2 * p2 + c3 * p3


def lagrange_selftest(sr):
    buf = np.zeros(64)
    buf[10] = 1.0
    at_zero = _lagrange4(buf, 10.0)
    peak_pos = -1
    best = -1
    for k in np.linspace(9.0, 11.0, 2001):
        v = _lagrange4(buf, k)
        if v > best:
            best, peak_pos = v, k
    return {
        "value_at_f0": round(float(at_zero), 9),
        "peak_position": round(float(peak_pos), 6),
        "timing_error_samples": round(abs(peak_pos - 10.0), 6),
        "pass": abs(at_zero - 1.0) < 1e-9 and abs(peak_pos - 10.0) <= 1.0,
    }


def _zc_index(x, center, radius):
    lo = max(0, center - radius)
    hi = min(x.size - 1, center + radius)
    idx = lo + int(np.argmin(np.abs(x[lo:hi + 1])))
    return idx


def siege_process(x, sr, env, engage_s=1.0, hold_s=4.0, cleave_ms=60.0,
                  xfade_ms=3.0, zc_snap=False, drift_shape="Tape-Stop",
                  decay=0.5, thru_duck=0.0, feedback=0.0, engage_fade_ms=5.0):
    n = x.size
    engage = int(engage_s * sr)
    length = int(round(cleave_ms * 1e-3 * sr))
    length = int(np.clip(length, 64, n - engage - 16))
    if zc_snap:
        radius = int(0.001 * sr)
        start = _zc_index(x, engage, radius)
        end = _zc_index(x, engage + length, radius)
        length = max(64, end - start)
        loop = x[start:start + length].copy()
    else:
        loop = x[engage:engage + length].copy()

    xfade = int(round(xfade_ms * 1e-3 * sr))
    xfade = int(np.clip(xfade, 0, length // 3))
    fade = int(round(engage_fade_ms * 1e-3 * sr))

    wet = np.zeros(n)
    out = x.copy()
    pos = float(length - 1) if drift_shape == "Reverse" else 0.0
    span = length - xfade if xfade > 0 else length
    wraps = []
    fb_lp = 0.0
    dc_x = 0.0
    dc_y = 0.0
    rng = np.random.default_rng(20261205)
    chop_offset = 0.0
    chop_target = 0.0
    chop_alpha = 1.0 - math.exp(-1.0 / max(1.0, 0.003 * sr))
    hold_end = min(n, engage + int(hold_s * sr))
    tau = 0.4 + 2.6 * float(np.clip(decay, 0.0, 1.0))

    for i in range(engage, n):
        t = (i - engage) / sr
        active = 1.0 if i < hold_end else 0.0

        # drift speed
        if drift_shape == "Tape-Stop":
            speed = 1.0 - (1.0 - 0.04) * (1.0 - math.exp(-t / tau))
        elif drift_shape == "Pitch-Up":
            speed = 1.0 + 0.8 * (1.0 - math.exp(-t / tau))
        elif drift_shape == "Reverse":
            speed = -1.0
        else:  # Random-Chop
            speed = 1.0

        step = speed if active else 0.0
        pos += step
        if drift_shape == "Random-Chop":
            chop_offset += (chop_target - chop_offset) * chop_alpha
            pos += chop_offset

        if pos >= length:
            pos -= span
            wraps.append(i)
            if drift_shape == "Random-Chop":
                chop_target = rng.uniform(-0.25, 0.25) * length
        elif pos < 0.0:
            pos += span
            wraps.append(i)
            if drift_shape == "Random-Chop":
                chop_target = rng.uniform(-0.25, 0.25) * length

        a = _lagrange4(loop, pos)
        if xfade > 0 and pos >= (length - xfade):
            h = (pos - (length - xfade)) / xfade
            hann = 0.5 - 0.5 * math.cos(math.pi * h)
            b = _lagrange4(loop, pos - (length - xfade))
            a = (1.0 - hann) * a + hann * b

        # feedback loop: delay-free tanh with DC blocker + damping LPF
        dc_y = a - dc_x + 0.9995 * dc_y
        dc_x = a
        fb_lp += 0.15 * (dc_y - fb_lp)
        w = a + float(np.clip(feedback, 0.0, 0.96)) * math.tanh(fb_lp)
        wet[i] = w

        wmix = w * (1.0 - thru_duck * env[i]) + x[i] * thru_duck
        if i < engage + fade:
            k = (i - engage) / max(1, fade)
        elif i > hold_end:
            k = max(0.0, 1.0 - (i - hold_end) / max(1, fade))
        else:
            k = 1.0
        out[i] = (1.0 - k) * x[i] + k * wmix

    return out, wet, {"wraps": wraps, "length": length, "xfade": xfade,
                      "engage": engage, "hold_end": hold_end}


def seam_click_metric(y, sr, info, baseline=None):
    d = np.abs(np.diff(y))
    base = 0.0
    if baseline is not None:
        base = float(np.percentile(np.abs(np.diff(baseline)), 99))
    wraps = list(info["wraps"])
    edges = [info["engage"], info["hold_end"]]
    seam = [float(np.max(d[max(0, i - 3):min(d.size, i + 3)])) for i in wraps] or [0.0]
    edge = [float(np.max(d[max(0, i - 3):min(d.size, i + 3)])) for i in edges] or [0.0]
    return {"seam_jump": round(float(np.max(seam)), 6),
            "edge_jump": round(float(np.max(edge)), 6),
            "baseline_p99": round(base, 6),
            "seam_ratio": round(float(np.max(seam) / (base + EPS)), 4)}


def hf_splash_ratio(y, sr, info):
    hi = signal.sosfilt(signal.butter(2, 6000.0, btype="high", fs=sr, output="sos"), y)
    e = hi ** 2
    r = int(10e-3 * sr)
    seam_e = 0.0
    for i in info["wraps"] + [info["engage"], info["hold_end"]]:
        seam_e += np.sum(e[max(0, i - r):min(e.size, i + r)])
    return float(seam_e / (np.sum(e) + EPS))


def feedback_stability(sr, fb=0.96, delay_ms=60.0, dur=5.0):
    n = int(dur * sr)
    L = int(delay_ms * 1e-3 * sr)
    buf = np.zeros(L)
    y = np.zeros(n)
    dc_x = dc_y = lp = 0.0
    for i in range(n):
        d = buf[i % L]
        dc_y = d - dc_x + 0.9995 * dc_y
        dc_x = d
        lp += 0.15 * (dc_y - lp)
        v = (0.5 if i == 0 else 0.0) + fb * math.tanh(lp)
        if not math.isfinite(v):
            v = 0.0
        buf[i % L] = v
        y[i] = v
    return {
        "feedback": fb, "delay_ms": delay_ms,
        "max_abs": round(float(np.max(np.abs(y))), 6),
        "tail_rms_db": round(rms_db(y[-int(0.5 * sr):]), 3),
        "finite": bool(np.all(np.isfinite(y))),
        "decays": bool(rms_db(y[-int(0.5 * sr):]) < rms_db(y[:int(0.5 * sr)])) if n > sr else True,
        "samples": y,
    }


# ---------------------------------------------------------------------------
# Stage 3 — PURGE / Pick-Tap / Pre-Sat / Limiter
# ---------------------------------------------------------------------------
def peaking_eq(x, sr, f0, q, gain_db):
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / sr
    alpha = math.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * math.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha / A
    b = np.array([b0, b1, b2]) / a0
    a = np.array([1.0, a1 / a0, a2 / a0])
    return signal.lfilter(b, a, x), (b, a)


def purge_curves(p, link=True, hpf_manual=30.0, lpf_manual=20000.0,
                 mid_freq=2200.0, mid_gain_db=0.0):
    p = float(np.clip(p, 0.0, 1.0))
    if link:
        hpf = 30.0 * (280.0 / 30.0) ** p
        lpf = min(18000.0, SR * 0.45) * ((5200.0 / min(18000.0, SR * 0.45)) ** p)
        mg = 4.5 * p
        mf = 2200.0
    else:
        hpf, lpf, mg, mf = hpf_manual, lpf_manual, mid_gain_db, mid_freq
    return hpf, min(lpf, SR * 0.45), mf, mg


def purge_process(x, sr, p, link=True, hpf_manual=30.0, lpf_manual=20000.0,
                  mid_freq=2200.0, mid_gain_db=0.0, pick_blend=0.0,
                  strike=None, stage0_clean=None):
    hpf, lpf, mf, mg = purge_curves(p, link, hpf_manual, lpf_manual,
                                    mid_freq, mid_gain_db)
    y = signal.sosfilt(signal.butter(2, hpf, btype="high", fs=sr, output="sos"), x)
    y = signal.sosfilt(signal.butter(2, lpf, btype="low", fs=sr, output="sos"), y)
    y, _ = peaking_eq(y, sr, mf, 1.1, mg)
    if pick_blend > 0.0 and strike is not None and stage0_clean is not None:
        tap = signal.sosfilt(signal.butter(2, 1200.0, btype="high", fs=sr, output="sos"),
                             stage0_clean)
        y = y + (pick_blend) * 0.6 * tap * strike
    return y


def purge_response(p=0.0, link=True):
    hpf, lpf, mf, mg = purge_curves(p, link)
    f = np.logspace(1.5, math.log10(SR / 2), 2000)
    _, h_hp = signal.sosfreqz(signal.butter(2, hpf, btype="high", fs=SR, output="sos"),
                              worN=f, fs=SR)
    _, h_lp = signal.sosfreqz(signal.butter(2, lpf, btype="low", fs=SR, output="sos"),
                              worN=f, fs=SR)
    _, (b, a) = peaking_eq(np.zeros(8), SR, mf, 1.1, mg)
    _, h_mid = signal.freqz(b, a, worN=f, fs=SR)
    return f, 20 * np.log10(np.maximum(np.abs(h_hp * h_lp * h_mid), EPS))


def shaper(x, gain, bias):
    y = np.tanh(gain * (x + 0.25 * bias) + bias) - math.tanh(bias)
    return y


def presat(x, drive, oversample=1):
    g = 1.0 + 8.0 * float(np.clip(drive, 0.0, 1.0))
    b = 0.35 * float(np.clip(drive, 0.0, 1.0))
    # Zero-Signal Bias Gate: bias only when signal is present
    level = np.abs(x)
    env = one_pole_env(level, SR, 5.0, 80.0)
    bias = b * np.clip((db(env) + 75.0) / 10.0, 0.0, 1.0)
    if oversample == 1:
        return np.array([shaper(v, g, bias[i]) for i, v in enumerate(x)])
    up = signal.resample_poly(x, oversample, 1)
    bup = np.interp(np.linspace(0, 1, up.size), np.linspace(0, 1, x.size), bias)
    y = np.array([shaper(v, g, bup[i]) for i, v in enumerate(up)])
    y = signal.resample_poly(y, 1, oversample)
    return y[: x.size]


def alias_ratio(x, sr, f0=7000.0):
    n = x.size
    w = signal.windows.hann(n)
    X = np.abs(np.fft.rfft(x * w))
    f = np.fft.rfftfreq(n, 1.0 / sr)
    total = np.sum(X ** 2) + EPS
    mask = f > 8000.0
    for k in range(1, int(sr / 2 / f0) + 1):
        fc = k * f0
        mask &= ~((f > fc - 60.0) & (f < fc + 60.0))
    return float(np.sum(X[mask] ** 2) / total)


def soft_limit(x, knee=0.80, ceiling_db=-0.1):
    ceil = 10.0 ** (ceiling_db / 20.0)
    a = np.abs(x)
    y = a.copy()
    over = a > knee
    y[over] = knee + (ceil - knee) * np.tanh((a[over] - knee) / (ceil - knee))
    return np.sign(x) * np.minimum(y, ceil)


# ---------------------------------------------------------------------------
# analysis helpers
# ---------------------------------------------------------------------------
def attack_sustain_contrast(x, sr):
    e = one_pole_env(x, sr, 5.0, 8.0)
    s = one_pole_env(x, sr, 80.0, 80.0)
    d = db(e) - db(s)
    return float(np.percentile(d, 99.5))


def proxy_metrics(x, sr, ir):
    wet = reamp_proxy.amp_proxy(np.asarray(x, dtype=np.float64), sr, ir)
    m = reamp_proxy.analyze(wet, sr)
    m["attack_sustain_db"] = round(attack_sustain_contrast(wet, sr), 2)
    return m, wet


def corr(a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if a.std() < EPS or b.std() < EPS:
        return 1.0
    return float(np.corrcoef(a, b)[0, 1])


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    ir = reamp_proxy.generate_ir(SR, TESTS / "ir_4x12_synthetic.wav")
    metrics = {"iteration": "2A", "sr": SR}

    # ---- DI-Brain calibration ----
    brain = {}
    signals = {}
    for name in DI:
        data, sr = load(TESTS / f"{name}.wav")
        x = mono_of(data)
        signals[name] = (x, sr)
        y, _ = stage0(x, sr)
        b = di_brain(y, sr)
        brain[name] = {**b, "clean": y, "gate_default": stage0(x, sr, gate_enable=True)[1]}
        metrics.setdefault("di_brain", {})[name] = {
            "peak_in_dbfs": round(peak_db(x), 3),
            "strike_mean": round(float(b["strike"].mean()), 5),
            "strike_p99": round(float(np.percentile(b["strike"], 99)), 5),
            "strike_max": round(float(b["strike"].max()), 5),
            "sustain_mean": round(float(b["sustain"].mean()), 5),
            "sustain_max": round(float(b["sustain"].max()), 5),
            "sustain_on_silence_max": round(float(b["sustain"][b["envelope"] < 0.02].max())
                                            if np.any(b["envelope"] < 0.02) else 0.0, 6),
            "delta_p99_db": round(float(np.percentile(b["delta_db"], 99)), 3),
        }

    # Stage 0 gate / headroom audit
    stage0_metrics = {}
    for name in DI:
        x, sr = signals[name]
        _, g_open = stage0(x, sr, gate_enable=True)
        env = brain[name]["envelope"]
        sil = env < 0.02
        loud = env > 0.20
        y_trim, _ = stage0(x, sr, trim_db=12.0)
        stage0_metrics[name] = {
            "input_peak_dbfs": round(peak_db(x), 3),
            "peak_after_dc_dbfs": round(peak_db(stage0(x, sr)[0]), 3),
            "peak_after_+12db_trim_dbfs": round(peak_db(y_trim), 3),
            "headroom_after_+12db_trim_db": round(-peak_db(y_trim), 3),
            "gate_gain_silence_mean": round(float(g_open[sil].mean()) if np.any(sil) else 1.0, 5),
            "gate_gain_loud_mean": round(float(g_open[loud].mean()) if np.any(loud) else 1.0, 5),
            "gate_attenuation_on_silence_db": round(
                float(db(max(float(g_open[sil].mean()) if np.any(sil) else 1.0, EPS))), 3),
        }
    metrics["stage0"] = stage0_metrics

    # level invariance: chug at 0 dB and -12 dB
    xc = signals["di_chug_dropE"][0]
    xc12 = xc * 10 ** (-12.0 / 20.0)
    b0 = di_brain(stage0(xc, SR)[0], SR)
    b12 = di_brain(stage0(xc12, SR)[0], SR)
    inv = {
        "strike_corr": round(corr(b0["strike"], b12["strike"]), 5),
        "sustain_corr": round(corr(b0["sustain"], b12["sustain"]), 5),
        "strike_pearson_raw": round(corr(b0["strike"], b12["strike"]), 5),
        "strike_p99_0": round(float(np.percentile(b0["strike"], 99)), 4),
        "strike_p99_12": round(float(np.percentile(b12["strike"], 99)), 4),
        "sustain_max_0": round(float(b0["sustain"].max()), 4),
        "sustain_max_12": round(float(b12["sustain"].max()), 4),
        "pass_corr": bool(min(corr(b0["strike"], b12["strike"]),
                              corr(b0["sustain"], b12["sustain"])) > 0.95),
    }
    metrics["di_brain_level_invariance"] = inv

    # ---- SIEGE ----
    lag = lagrange_selftest(SR)
    metrics["lagrange_selftest"] = lag
    sr_sizes = {}
    for sr in (44100, 48000, 88200, 96000, 176400, 192000):
        need = int(sr * 1.0) + 2
        sr_sizes[str(sr)] = {
            "max_loop_s": 1.0, "need_samples": need,
            "ring_size": int(2 ** math.ceil(math.log2(need))),
            "bytes_float32": int(2 ** math.ceil(math.log2(need))) * 4,
        }
    metrics["ring_buffers"] = sr_sizes

    # 8 s excerpts for SIEGE
    ex_len = int(8 * SR)
    sieges = {}
    siege_click = {}
    siege_metrics = {}
    engage_map = {"di_chug_dropE": 3.0, "di_lead_plus24": 1.5}
    for name in ("di_chug_dropE", "di_lead_plus24"):
        x = signals[name][0][:ex_len]
        env = brain[name]["envelope"][:ex_len]
        eng = engage_map[name]
        variants = {
            "no_xfade": dict(xfade_ms=0.0, zc_snap=False),
            "hann_3ms": dict(xfade_ms=3.0, zc_snap=False),
            "hann_3ms_zc": dict(xfade_ms=3.0, zc_snap=True),
        }
        for vname, vp in variants.items():
            y, wet, info = siege_process(x, SR, env, engage_s=eng, hold_s=4.0,
                                         cleave_ms=60.0, decay=0.5,
                                         thru_duck=0.0, **vp)
            click = seam_click_metric(y, SR, info, baseline=x)
            splash = hf_splash_ratio(y, SR, info)
            siege_click.setdefault(vname, {})[name] = {
                **click,
                "hf_splash_ratio": round(splash, 6),
            }
            if vname == "hann_3ms_zc":
                sieges[name] = (x, y, wet, info)
                write_wav(f"siege_{name}.wav", y)

    # drift modes + thru/duck + feedback
    x = signals["di_chug_dropE"][0][:ex_len]
    env = brain["di_chug_dropE"]["envelope"][:ex_len]
    drift = {}
    for mode in ("Tape-Stop", "Pitch-Up", "Random-Chop", "Reverse"):
        y, wet, info = siege_process(x, SR, env, engage_s=3.0, hold_s=4.0,
                                     cleave_ms=60.0, decay=0.5,
                                     drift_shape=mode, xfade_ms=3.0, zc_snap=True)
        hold = slice(min(info["engage"], y.size), min(info["hold_end"], y.size))
        drift[mode] = {"rms_db_hold": round(rms_db(y[hold]), 3),
                       "seam_ratio": seam_click_metric(y, SR, info, baseline=x)["seam_ratio"]}
        write_wav(f"siege_drift_{mode.lower().replace('-', '_')}.wav", y)

    y_duck, _, _ = siege_process(x, SR, env, engage_s=3.0, hold_s=4.0,
                                 cleave_ms=60.0, xfade_ms=3.0, zc_snap=True,
                                 thru_duck=0.7)
    write_wav("siege_thru_duck.wav", y_duck)

    fb = feedback_stability(SR, fb=0.96)
    fb.pop("samples")

    # reamp SIEGE outputs for IMD/crest check
    siege_reamp = {}
    for name in ("di_chug_dropE", "di_lead_plus24"):
        xd, yd, wet, _ = sieges[name]
        ir2 = reamp_proxy.generate_ir(SR, None)
        dry_m, _ = proxy_metrics(xd, SR, ir2)
        wet_m, re_y = proxy_metrics(yd, SR, ir2)
        siege_reamp[name] = {"dry_proxy": dry_m, "siege_proxy": wet_m}
        write_wav(f"siege_reamped_{name}.wav", re_y)

    metrics["siege"] = {
        "click_variants": siege_click,
        "drift_modes": drift,
        "feedback_96pct": fb,
        "reamp_proxy": siege_reamp,
        "thru_duck_rms_db": round(rms_db(y_duck), 3),
    }

    # ---- PURGE ----
    purge_metrics = {}
    ir2 = reamp_proxy.generate_ir(SR, None)
    for name in ("di_chug_dropE", "di_lead_plus24"):
        x = signals[name][0]
        b = di_brain(stage0(x, SR)[0], SR)
        purge_metrics[name] = {}
        for p in (0.0, 0.3, 0.7, 1.0):
            y = purge_process(x, SR, p, pick_blend=0.0)
            m, wet = proxy_metrics(y, SR, ir2)
            low = signal.sosfilt(signal.butter(4, 120.0, btype="low", fs=SR, output="sos"), wet)
            m["sub_mud_db"] = round(rms_db(low), 3)
            low_pre = signal.sosfilt(signal.butter(4, 120.0, btype="low", fs=SR, output="sos"), y)
            m["pre_sub_mud_db"] = round(rms_db(low_pre), 3)
            purge_metrics[name][str(p)] = m
        # pick-tap at PURGE=0.7
        y_tap = purge_process(x, SR, 0.7, pick_blend=0.5,
                              strike=b["strike"], stage0_clean=stage0(x, SR)[0])
        mt, wet_tap = proxy_metrics(y_tap, SR, ir2)
        low = signal.sosfilt(signal.butter(4, 120.0, btype="low", fs=SR, output="sos"), wet_tap)
        mt["sub_mud_db"] = round(rms_db(low), 3)
        purge_metrics[name]["pick_tap_0.7"] = mt

    # pre-sat alias test on 7 kHz
    t = np.arange(int(2 * SR)) / SR
    tone = 0.5 * np.sin(2 * np.pi * 7000.0 * t)
    alias = {}
    for os_factor in (1, 2, 4):
        y = presat(tone, 0.8, os_factor)
        alias[str(os_factor)] = round(alias_ratio(y, SR, 7000.0), 8)
    # limiter
    probe = np.linspace(-2.0, 2.0, 4001)
    lim = soft_limit(probe)
    lin_err = float(np.max(np.abs(soft_limit(np.array([-0.794, 0.794])) -
                                 np.array([-0.794, 0.794]))))
    limiter = {
        "linear_error_at_minus2dbfs": round(lin_err, 10),
        "ceiling_dbfs": round(float(db(np.max(np.abs(lim)))), 4),
        "input_at_1.0_output": round(float(soft_limit(np.array([1.0]))[0]), 6),
        "curve_in": probe.tolist()[::20],
        "curve_out": lim.tolist()[::20],
    }
    metrics["purge"] = purge_metrics
    metrics["purge_curves"] = [
        {"purge": p, "hpf_hz": round(purge_curves(p)[0], 2),
         "lpf_hz": round(purge_curves(p)[1], 2),
         "mid_gain_db": round(purge_curves(p)[3], 3)}
        for p in (0.0, 0.3, 0.7, 1.0)
    ]
    metrics["presat_alias_ratio"] = alias
    metrics["presat_recommendation"] = (
        "2x oversampling recommended" if alias["1"] > 1e-4 else
        "1x with PURGE LPF is acceptable")
    metrics["limiter"] = limiter

    # ---- plots ----
    plot_di_brain(brain, signals, b0, b12)
    plot_siege(signals, sieges, siege_click, drift, y_duck, fb)
    plot_purge(purge_metrics, alias, limiter)

    metrics["artifacts"] = {
        "di_brain_calibration": "docs/reports/iter_2A_plots/di_brain_calibration.png",
        "siege_temporal_analysis": "docs/reports/iter_2A_plots/siege_temporal_analysis.png",
        "purge_and_safety_analysis": "docs/reports/iter_2A_plots/purge_and_safety_analysis.png",
        "visual_summary_collage": "docs/reports/iter_2A_plots/visual_summary_collage.png",
    }
    brain_ok = (all(metrics["di_brain"][n]["strike_p99"] > 0.5 for n in DI)
                and all(metrics["di_brain"][n]["sustain_on_silence_max"] < 0.05 for n in DI)
                and metrics["di_brain"]["di_chug_dropE"]["sustain_mean"]
                    < metrics["di_brain"]["di_lead_plus24"]["sustain_mean"])
    metrics["pass"] = {
        "lagrange": lag["pass"],
        "level_invariance": inv["pass_corr"],
        "di_brain_behavior": bool(brain_ok),
        "feedback_stable": fb["finite"] and fb["max_abs"] < 2.0,
        "limiter_linear": lin_err == 0.0,
        "limiter_ceiling": abs(float(db(np.max(np.abs(lim)))) + 0.1) < 0.02,
    }
    (OUT / "proto_2a_metrics.json").write_text(json.dumps(
        metrics, indent=2,
        default=lambda o: bool(o) if isinstance(o, np.bool_) else
                          int(o) if isinstance(o, np.integer) else
                          float(o)))
    build_collage()
    print(json.dumps({"pass": metrics["pass"], "out": str(OUT)}, indent=2, default=str))


# ---------------------------------------------------------------------------
# plotting
# ---------------------------------------------------------------------------
def _style(ax, title, xlabel="time (s)", ylabel=""):
    ax.set_title(title, fontsize=9)
    ax.set_xlabel(xlabel, fontsize=8)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=8)
    ax.grid(alpha=0.25)
    ax.tick_params(labelsize=7)


def plot_di_brain(brain, signals, b0, b12):
    names = DI
    fig, axes = plt.subplots(len(names) + 1, 2, figsize=(16, 3.0 * (len(names) + 1)))
    for row, name in enumerate(names):
        x, sr = signals[name]
        b = brain[name]
        t = np.arange(x.size) / sr
        step = max(1, x.size // 40000)
        axes[row, 0].plot(t[::step], x[::step], lw=0.35, color="#4a90c2")
        _style(axes[row, 0], f"{name}: waveform", ylabel="amp")
        ax = axes[row, 1]
        ax.plot(t[::step], b["strike"][::step], lw=0.7, color="#d94b3a", label="STRIKE")
        ax.plot(t[::step], b["sustain"][::step], lw=0.7, color="#3aa76d", label="TAIL")
        ax.plot(t[::step], b["envelope"][::step], lw=0.6, color="#d9b24a",
                alpha=0.7, label="ENV")
        ax.set_ylim(-0.03, 1.03)
        _style(axes[row, 1], f"{name}: DI-Brain outputs", ylabel="0..1")
        ax.legend(fontsize=7, loc="upper right")

    t = np.arange(b0["strike"].size) / SR
    step = max(1, t.size // 40000)
    ax = axes[-1, 0]
    ax.plot(t[::step], b0["strike"][::step], lw=0.7, label="STRIKE 0 dB")
    ax.plot(t[::step], b12["strike"][::step], lw=0.7, alpha=0.7, label="STRIKE -12 dB")
    ax.set_ylim(-0.03, 1.03)
    _style(ax, "Level invariance: STRIKE (chug)", ylabel="0..1")
    ax.legend(fontsize=7)
    ax = axes[-1, 1]
    ax.plot(t[::step], b0["sustain"][::step], lw=0.7, label="TAIL 0 dB")
    ax.plot(t[::step], b12["sustain"][::step], lw=0.7, alpha=0.7, label="TAIL -12 dB")
    ax.set_ylim(-0.03, 1.03)
    _style(ax, "Level invariance: TAIL (chug)", ylabel="0..1")
    ax.legend(fontsize=7)

    fig.suptitle("GLITCH KNIGHT — ITERATION 2A — STAGE 0 + DI-BRAIN CALIBRATION",
                 fontsize=14, y=0.998)
    fig.tight_layout(rect=[0, 0, 1, 0.985])
    fig.savefig(OUT / "di_brain_calibration.png", dpi=105)
    plt.close(fig)


def plot_siege(signals, sieges, click, drift, y_duck, fb):
    fig, axes = plt.subplots(2, 2, figsize=(16, 8))
    x, y, wet, info = sieges["di_chug_dropE"]
    t = np.arange(x.size) / SR
    axes[0, 0].plot(t, x / (np.max(np.abs(x)) + EPS), lw=0.4, color="#4a90c2", label="dry")
    axes[0, 0].plot(t, y / (np.max(np.abs(y)) + EPS), lw=0.5, color="#d9b24a", label="SIEGE")
    axes[0, 0].axvline(info["engage"] / SR, color="#d94b3a", ls="--", lw=0.8)
    axes[0, 0].axvline(info["hold_end"] / SR, color="#d94b3a", ls="--", lw=0.8)
    axes[0, 0].set_xlim(2.6, min(7.2, t[-1]))
    _style(axes[0, 0], "SIEGE capture/hold/release (chug excerpt)", ylabel="norm")
    axes[0, 0].legend(fontsize=7)

    ax = axes[0, 1]
    variants = ["no_xfade", "hann_3ms", "hann_3ms_zc"]
    xx = np.arange(len(variants))
    for name, color in (("di_chug_dropE", "#d94b3a"), ("di_lead_plus24", "#4a90c2")):
        vals = [max(click[v][name]["seam_ratio"], 1e-6) for v in variants]
        ax.bar(xx + (0.18 if name.startswith("di_lead") else -0.18), vals, width=0.34,
               color=color, label=name)
    ax.set_xticks(xx)
    ax.set_xticklabels(["no xfade", "Hann 3ms", "Hann+ZC"], fontsize=8)
    ax.set_yscale("log")
    _style(ax, "Seam discontinuity / dry p99 slope", xlabel="", ylabel="ratio")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.25, axis="y")

    ax = axes[1, 0]
    tt = np.linspace(0, 4, 400)
    decay = 0.5
    tau = 0.4 + 2.6 * decay
    ax.plot(tt, 1 - (1 - 0.04) * (1 - np.exp(-tt / tau)), label="Tape-Stop")
    ax.plot(tt, 1 + 0.8 * (1 - np.exp(-tt / tau)), label="Pitch-Up")
    ax.plot(tt, np.ones_like(tt), label="Reverse (|v|=1)")
    ax.plot(tt, 1 + 0.15 * np.sin(2 * np.pi * 1.7 * tt), label="Random-Chop (mod)")
    _style(ax, "Drift speed profiles (CORE_DECAY=0.5)", ylabel="speed")
    ax.legend(fontsize=7)

    ax = axes[1, 1]
    env = np.clip(np.abs(signals["di_chug_dropE"][0][:y_duck.size]), 0, 1)
    ss = signal.sosfilt(signal.butter(2, 20, btype="low", fs=SR, output="sos"), env)
    ax.plot(tt[:y_duck.size] if y_duck.size == tt.size else np.arange(y_duck.size) / SR,
            ss[:y_duck.size], lw=0.7, color="#3aa76d", label="live env")
    ax.plot(np.arange(y_duck.size) / SR, 1 - 0.7 * ss[:y_duck.size], lw=0.7,
            color="#d9b24a", label="wet gain (duck=0.7)")
    ax.set_xlim(2.6, 7.2)
    _style(ax, "IMD-Choking: THRU/Duck gain", ylabel="gain")
    ax.legend(fontsize=7)

    fig.suptitle("GLITCH KNIGHT — ITERATION 2A — STAGE 1 SIEGE TEMPORAL CORE",
                 fontsize=14, y=0.998)
    fig.tight_layout(rect=[0, 0, 1, 0.985])
    fig.savefig(OUT / "siege_temporal_analysis.png", dpi=105)
    plt.close(fig)


def plot_purge(purge_metrics, alias, limiter):
    fig, axes = plt.subplots(2, 2, figsize=(16, 8))
    ax = axes[0, 0]
    for p, color in ((0.0, "#4a90c2"), (0.3, "#3aa76d"), (0.7, "#d9b24a"), (1.0, "#d94b3a")):
        f, mag = purge_response(p)
        ax.semilogx(f, mag, lw=1.0, color=color, label=f"PURGE {int(p*100)}%")
    ax.set_xlim(20, SR / 2)
    ax.set_ylim(-30, 8)
    _style(ax, "PURGE magnitude response (macro link)", xlabel="Hz", ylabel="dB")
    ax.legend(fontsize=7)

    ax = axes[0, 1]
    ps = ["0.0", "0.3", "0.7", "1.0"]
    for name, color in (("di_chug_dropE", "#d94b3a"), ("di_lead_plus24", "#4a90c2")):
        sub = [purge_metrics[name][p]["sub_mud_db"] for p in ps]
        ax.plot([float(p) for p in ps], sub, marker="o", color=color,
                label=f"{name} <120 Hz")
    _style(ax, "Post-proxy Sub-Mud absolute level vs PURGE",
           xlabel="PURGE", ylabel="dBFS (RMS <120 Hz)")
    ax.legend(fontsize=7)

    ax = axes[1, 0]
    labels = ["1x", "2x", "4x"]
    vals = [alias["1"], alias["2"], alias["4"]]
    ax.bar(labels, vals, color=["#d94b3a", "#d9b24a", "#3aa76d"])
    ax.set_yscale("log")
    _style(ax, "Pre-Sat 7 kHz stress: non-harmonic alias ratio >8 kHz",
           xlabel="oversampling", ylabel="ratio")
    for i, v in enumerate(vals):
        ax.text(i, v * 1.3, f"{v:.1e}", ha="center", fontsize=8)

    ax = axes[1, 1]
    pin = np.array(limiter["curve_in"])
    pout = np.array(limiter["curve_out"])
    ax.plot(pin, pout, color="#d9b24a", lw=1.2, label="soft limiter")
    ax.plot([-2, 2], [-2, 2], color="#4a90c2", lw=0.8, ls="--", label="linear")
    ax.axvline(0.8, color="#d94b3a", lw=0.7, ls=":", label="knee 0.80")
    _style(ax, "Safety soft-limiter transfer (ceiling -0.1 dBFS)",
           xlabel="in", ylabel="out")
    ax.legend(fontsize=7)

    fig.suptitle("GLITCH KNIGHT — ITERATION 2A — STAGE 3 PURGE + SAFETY",
                 fontsize=14, y=0.998)
    fig.tight_layout(rect=[0, 0, 1, 0.985])
    fig.savefig(OUT / "purge_and_safety_analysis.png", dpi=105)
    plt.close(fig)


def build_collage():
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                  "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
            if Path(f).exists():
                return ImageFont.truetype(f, size)
        return ImageFont.load_default()

    imgs = [Image.open(OUT / n).convert("RGB") for n in
            ("di_brain_calibration.png", "siege_temporal_analysis.png",
             "purge_and_safety_analysis.png")]
    width = 1800
    scaled = []
    for im in imgs:
        im.thumbnail((width - 40, 1200), Image.LANCZOS)
        scaled.append(im)
    H = 120 + sum(i.height + 18 for i in scaled)
    canvas = Image.new("RGB", (width, H), (24, 24, 28))
    d = ImageDraw.Draw(canvas)
    d.text((24, 16), "GLITCH KNIGHT — ITERATION 2A — DSP FOUNDATION", font=font(26),
           fill=(232, 208, 150))
    d.text((24, 52), "Stage 0 + DI-Brain / Stage 1 SIEGE / Stage 3 PURGE + Safety",
           font=font(14), fill=(190, 190, 200))
    y = 90
    for im in scaled:
        canvas.paste(im, (20, y))
        y += im.height + 18
    canvas.save(OUT / "visual_summary_collage.png")


if __name__ == "__main__":
    main()
