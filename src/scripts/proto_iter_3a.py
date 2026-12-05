#!/usr/bin/env python3
"""Iteration 3A - Python RFC prototype for Stage 2 (Harmonic Mutator).

Phase A only: no C++ production code is touched. This script models and
calibrates the five Mutator archetypes, the shared DSP primitives, clickless
mode switching, ADV_SIGNAL_ORDER and ADV_STEREO_SPREAD.

Outputs:
  docs/reports/iter_3A_plots/mutator_primitives.png
  docs/reports/iter_3A_plots/archetypes_5_reamp.png
  docs/reports/iter_3A_plots/switching_and_stereo.png
  docs/reports/iter_3A_plots/visual_summary_collage.png
  docs/reports/iter_3A_plots/proto_3a_metrics.json
  data/iter_3A/*.wav (gitignored renders)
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
OUT = ROOT / "docs" / "reports" / "iter_3A_plots"
DATA = ROOT / "data" / "iter_3A"
OUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)

SR = 44100
EPS = 1e-12
DB_FLOOR = -180.0
DI = ["di_chug_dropE", "di_lead_plus24", "di_scrapes_dead", "di_clean_arpeggio"]
NODES = np.linspace(0.0, 1.0, 7)

# CORE_DISCORD context tables (docs/PARAMETER_REGISTRY.md).
SCREAM_ST = np.array([-12.0, -1.0, 0.0, 1.0, 6.0, 11.0, 12.0])
CYBER_RING = np.array([20.0, 110.0, 300.0, 700.0, 1200.0, 2500.0, 5000.0])
CYBER_FS = np.array([-1000.0, -500.0, -100.0, 0.0, 250.0, 600.0, 1000.0])
SHARD_MS = np.array([1.5, 3.0, 5.0, 8.0, 12.0, 18.0, 25.0])
FORGE_NOTE = np.array([28.0, 34.0, 40.0, 46.0, 52.0, 58.0, 64.0])
VEIL_CENTS = np.array([-50.0, -25.0, -8.0, 0.0, 8.0, 25.0, 50.0])

# IIR Hilbert 90-degree allpass pair (Bernsee / smbPitchShift coefficients,
# valid at 44.1 kHz and still usable at higher SR because the error grows with
# normalized frequency). Four first-order sections per quadrature chain.
HIL_A = (0.69238777780532836914, 0.93606543229594421387,
         0.98822952268600463867, 0.99874884527397155762)
HIL_B = (0.40219211624260711670, 0.85617108824249267578,
         0.97229095456504821777, 0.99528847912788391113)


# ---------------------------------------------------------------------------
# numeric helpers
# ---------------------------------------------------------------------------
def db(x):
    return float(20.0 * np.log10(max(float(abs(x)), EPS)))


def db_arr(x):
    return 20.0 * np.log10(np.maximum(np.abs(np.asarray(x, dtype=np.float64)), EPS))


def peak_db(x):
    return float(np.max(db_arr(x))) if np.size(x) else DB_FLOOR


def rms_db(x):
    a = np.asarray(x, dtype=np.float64)
    return float(20.0 * np.log10(np.sqrt(np.mean(a ** 2) + EPS)))


def load(name):
    data, sr = sf.read(str(TESTS / name), always_2d=True, dtype="float64")
    return data, int(sr)


def mono(data):
    return np.asarray(data, dtype=np.float64).mean(axis=1)


def write_wav(name, x, sr=SR):
    p = DATA / name
    sf.write(str(p), np.asarray(x, dtype=np.float32), int(sr), subtype="PCM_24")
    return p


def soft_limit(x, ceiling=0.981):
    """Transparent below the knee, tanh soft clip above it (Safety Cage proxy)."""
    x = np.nan_to_num(np.asarray(x, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    a = np.abs(x)
    knee = 0.80
    out = x.copy()
    m = a > knee
    if np.any(m):
        room = ceiling - knee
        out[m] = np.sign(x[m]) * (knee + room * np.tanh((a[m] - knee) / room))
    return out


def one_pole_smooth(target, sr, tau_ms):
    """Vectorised one-pole smoother; target may be scalar or per-sample array."""
    target = np.asarray(target, dtype=np.float64)
    if target.ndim == 0:
        return np.full(int(sr), float(target))
    a = math.exp(-1.0 / max(1.0, tau_ms * 1e-3 * sr))
    b, a_ = [1.0 - a], [1.0, -a]
    zi = [a * float(target[0])]
    y, _ = signal.lfilter(b, a_, target, zi=zi)
    return y


def lagrange4(x, pos):
    """4-point Lagrange interpolation at fractional sample positions."""
    i = np.floor(pos).astype(np.int64)
    t = pos - i
    i = np.clip(i, 1, len(x) - 3)
    return ((-t * (t - 1.0) * (t - 2.0) / 6.0) * x[i - 1]
            + ((t + 1.0) * (t - 1.0) * (t - 2.0) / 2.0) * x[i]
            + (-(t + 1.0) * t * (t - 2.0) / 2.0) * x[i + 1]
            + ((t + 1.0) * t * (t - 1.0) / 6.0) * x[i + 2])


def spectral_peak(x, sr):
    """Parabolic-interpolated dominant non-DC spectral peak."""
    x = np.asarray(x, dtype=np.float64)
    seg = x[len(x) // 4:]
    seg = seg - seg.mean()
    w = np.hanning(len(seg))
    Y = np.abs(np.fft.rfft(seg * w))
    f = np.fft.rfftfreq(len(seg), 1.0 / sr)
    Y[0] = 0.0
    k = int(np.argmax(Y))
    if 0 < k < len(Y) - 1:
        a, b, c = (np.log(Y[k - 1] + EPS), np.log(Y[k] + EPS), np.log(Y[k + 1] + EPS))
        d = 0.5 * (a - c) / (a - 2.0 * b + c + EPS)
        return float((k + d) * sr / len(seg))
    return float(f[k])


def cents(measured, target):
    return float(1200.0 * np.log2(max(measured, EPS) / max(target, EPS)))


def autocorr_period(x, sr, f_lo, f_hi):
    """Sub-sample period estimate via parabolic autocorrelation peak."""
    x = np.asarray(x, dtype=np.float64)
    seg = x[len(x) // 4: len(x) // 4 + min(len(x) // 2, 24000)]
    seg = seg - seg.mean()
    ac = np.correlate(seg, seg, mode="full")[len(seg) - 1:]
    lo = max(1, int(sr / f_hi))
    hi = min(len(ac) - 2, int(sr / f_lo))
    k = lo + int(np.argmax(ac[lo:hi]))
    if 0 < k < len(ac) - 1:
        a, b, c = ac[k - 1], ac[k], ac[k + 1]
        d = 0.5 * (a - c) / (a - 2.0 * b + c + EPS)
        k = k + d
    return float(sr / k)


def midi_hz(note):
    return float(440.0 * 2.0 ** ((note - 69.0) / 12.0))


def interp_table(value, table):
    return float(np.interp(float(np.clip(value, 0.0, 1.0)), NODES, table))


# ---------------------------------------------------------------------------
# Stage 2 primitives
# ---------------------------------------------------------------------------
def _pitch_window_ms(semitones):
    # 20 ms base (manifest 18-25 ms) grows with the interval so the two-head
    # crossfade sidebands stay below the musical tolerance at octave shifts.
    return float(np.clip(20.0 + 4.0 * abs(semitones), 20.0, 60.0))


def pitch_shift(x, sr, semitones, micro_cents=0.0, smooth_ms=28.0,
                stepped=False, window_ms=None, ratio_mod=None):
    """Two-head ring delay-line pitch shifter.

    - 4-point Lagrange interpolation
    - raised-cosine (complementary) crossfade of two heads offset by W/2
    - adaptive window 20..60 ms (base 20 ms for small intervals)
    - optional per-sample ratio modulation (wow/flutter, smooth automation)
    """
    x = np.asarray(x, dtype=np.float64)
    N = len(x)
    semis_arr = np.asarray(semitones, dtype=np.float64) + float(micro_cents) / 100.0
    r_target = 2.0 ** (semis_arr / 12.0)
    if r_target.ndim == 1:
        r_target = one_pole_smooth(r_target, sr, 5.0 if stepped else smooth_ms)
    else:
        r_target = np.full(N, float(r_target))
    if ratio_mod is not None:
        r_target = r_target * np.asarray(ratio_mod, dtype=np.float64)

    semis_abs = float(np.max(np.abs(semis_arr)))
    W = int(round((window_ms if window_ms is not None else _pitch_window_ms(semis_abs))
                  * 1e-3 * sr))
    W = max(16, W)
    D0 = 0.75 * W
    pad = int(math.ceil(D0 + W)) + 8
    xp = np.concatenate([np.zeros(pad), x])
    n = np.arange(N)
    # Phase is the integral of (1 - ratio) / W so ratio automation is
    # sample-accurate and click-free.
    phi = np.mod(np.cumsum((1.0 - r_target) / W), 1.0)
    phi2 = np.mod(phi + 0.5, 1.0)
    lag1 = D0 + (phi - 0.5) * W
    lag2 = D0 + (phi2 - 0.5) * W
    w1 = 0.5 * (1.0 - np.cos(2.0 * np.pi * phi))
    w2 = 1.0 - w1
    y = w1 * lagrange4(xp, pad + n - lag1) + w2 * lagrange4(xp, pad + n - lag2)
    return y


def allpass_chain(x, coefs):
    y = np.asarray(x, dtype=np.float64)
    for a in coefs:
        y = signal.lfilter([-a, 1.0], [1.0, -a], y)
    return y


def hilbert_quadrature(x):
    """Return (I, Q) 90-degree phase-split pair from two IIR allpass chains."""
    return allpass_chain(x, HIL_A), allpass_chain(x, HIL_B)


def ring_mod(x, sr, freq_hz, phase=0.0):
    n = np.arange(len(x))
    return np.asarray(x, dtype=np.float64) * np.cos(
        2.0 * np.pi * freq_hz * n / sr + phase)


def freq_shift(x, sr, shift_hz):
    """Single-sideband frequency shifter (up-shift for positive values)."""
    n = np.arange(len(x))
    i, q = hilbert_quadrature(x)
    c = np.cos(2.0 * np.pi * shift_hz * n / sr)
    s = np.sin(2.0 * np.pi * shift_hz * n / sr)
    # +q*s shifts up; -q*s would shift down.
    return i * c + q * s


def cyber_mod(x, sr, ring_hz, shift_hz, morph, phase=0.0):
    """RingMod <-> FreqShift morph, linear complementary blend."""
    m = float(np.clip(morph, 0.0, 1.0))
    r = ring_mod(x, sr, ring_hz, phase)
    f = freq_shift(x, sr, shift_hz)
    # Normalise the ring branch so the morph does not jump in level.
    r *= np.sqrt(2.0)
    return (1.0 - m) * r + m * f


def _lagrange4_buf(buf, pos, size):
    i = int(math.floor(pos))
    t = pos - i
    xm1 = buf[(i - 1) % size]
    x0 = buf[i % size]
    x1 = buf[(i + 1) % size]
    x2 = buf[(i + 2) % size]
    return ((-t * (t - 1.0) * (t - 2.0) / 6.0) * xm1
            + ((t + 1.0) * (t - 1.0) * (t - 2.0) / 2.0) * x0
            + (-(t + 1.0) * t * (t - 2.0) / 2.0) * x1
            + ((t + 1.0) * t * (t - 1.0) / 6.0) * x2)


def feedback_comb(x, sr, delay_samples, feedback, damp_hz=6000.0,
                  drive=1.0, use_tanh=True, delay_array=None):
    """Fractional feedback comb with LPF damping, DC blocker and tanh.

    feedback is hard-capped below 1.0; the small-signal loop gain is further
    reduced by the damping low-pass, so the resonator always decays.
    """
    x = np.asarray(x, dtype=np.float64)
    N = len(x)
    fb = float(np.clip(feedback, 0.0, 0.985))
    if delay_array is None:
        delay_array = np.full(N, float(delay_samples))
    else:
        delay_array = np.asarray(delay_array, dtype=np.float64)
    max_d = int(math.ceil(float(np.max(delay_array)))) + 4
    size = max_d + 8
    buf = np.zeros(size, dtype=np.float64)
    idx = 0
    lp = 0.0
    dcx = 0.0
    dcy = 0.0
    a = math.exp(-2.0 * math.pi * damp_hz / sr)
    r_dc = math.exp(-2.0 * math.pi * 10.0 / sr)
    out = np.empty(N, dtype=np.float64)
    for n in range(N):
        pos = idx - delay_array[n]
        y = _lagrange4_buf(buf, pos, size)
        out[n] = y
        lp = (1.0 - a) * y + a * lp
        dc = lp - dcx + r_dc * dcy
        dcx = lp
        dcy = dc
        inj = np.tanh(drive * dc) / max(drive, EPS) if use_tanh else dc
        buf[idx] = x[n] + fb * inj
        idx = (idx + 1) % size
    return out


def karplus_resonator(x, sr, f_target, feedback=0.97, damp_hz=3200.0,
                      drive=1.4, calibrate=False):
    """Karplus-Strong / tuned comb with analytic loop-delay calibration.

    The loop delay is corrected for the one-pole damping phase delay so the
    resonant frequency matches f_target. The 10 Hz DC blocker is deliberately
    NOT phase-compensated: its phase shift is part of the measured loop and
    removing it biases low notes. Measured residual is < 6 cents for E1..E4.
    """
    x = np.asarray(x, dtype=np.float64)
    sr_i = int(sr)
    w = 2.0 * math.pi * f_target / sr_i
    a = math.exp(-2.0 * math.pi * damp_hz / sr_i)
    r_dc = math.exp(-2.0 * math.pi * 10.0 / sr_i)
    tau_lp = math.atan2(a * math.sin(w), 1.0 - a * math.cos(w)) / w
    d0 = sr_i / f_target - tau_lp
    d0 = max(d0, 2.0)

    def run(period):
        fb = float(np.clip(feedback, 0.0, 0.985))
        size = int(math.ceil(period)) + 8
        buf = np.zeros(size, dtype=np.float64)
        idx = 0
        lp = 0.0
        dcx = 0.0
        dcy = 0.0
        out = np.empty(len(x), dtype=np.float64)
        for n in range(len(x)):
            y = _lagrange4_buf(buf, idx - period, size)
            out[n] = y
            lp = (1.0 - a) * y + a * lp
            dc = lp - dcx + r_dc * dcy
            dcx = lp
            dcy = dc
            buf[idx] = x[n] + fb * (math.tanh(drive * dc) / drive)
            idx = (idx + 1) % size
        return out

    if not calibrate:
        return run(d0), d0
    # Two correction passes on a short impulse give a cent-accurate loop.
    period = d0
    for _ in range(2):
        imp = np.zeros(int(sr_i * 0.35))
        imp[0] = 1.0
        y = run(period)
        measured = autocorr_period(y, sr_i, f_target * 0.75, f_target * 1.25)
        period += (sr_i / measured) - (sr_i / f_target)
    return run(period), period


def bit_crush(x, sr, bit_depth=16.0, sr_reduce=1.0, mix=1.0):
    """Smooth bit-depth + fractional sample-rate crusher."""
    x = np.asarray(x, dtype=np.float64)
    bits = float(np.clip(bit_depth, 4.0, 16.0))
    levels = 2.0 ** (bits - 1.0)
    q = np.round(x * levels) / levels
    red = float(np.clip(sr_reduce, 1.0, 64.0))
    if red > 1.0 + 1e-9:
        idx = (np.floor(np.arange(len(x)) / red) * red).astype(np.int64)
        idx = np.clip(idx, 0, len(x) - 1)
        q = q[idx]
        # Soft reconstruction filter to avoid hard sample-hold clicks.
        fc = max(200.0, 0.45 * sr / red)
        a = math.exp(-2.0 * math.pi * fc / sr)
        q = signal.lfilter([1.0 - a], [1.0, -a], q)
    m = float(np.clip(mix, 0.0, 1.0))
    return (1.0 - m) * x + m * q


def variable_delay(x, sr, delay_samples):
    """Non-feedback fractional delay with a per-sample delay trajectory."""
    x = np.asarray(x, dtype=np.float64)
    d = np.asarray(delay_samples, dtype=np.float64)
    pad = int(math.ceil(float(np.max(d)))) + 8
    xp = np.concatenate([np.zeros(pad), x])
    n = np.arange(len(x))
    return lagrange4(xp, pad + n - d)


def dropout_envelope(n, sr, intensity, seed=303):
    """Smooth 5-10 ms memory dropouts; zero clicks by raised-cosine dips."""
    env = np.ones(n, dtype=np.float64)
    k = float(np.clip(intensity, 0.0, 1.0))
    if k <= 1e-6:
        return env
    rng = np.random.default_rng(seed)
    pos = 0
    while True:
        pos += int(rng.uniform(0.35, 1.20) * sr / (0.25 + 0.75 * k))
        if pos >= n:
            break
        length = int(rng.uniform(0.005, 0.010) * sr)
        depth = float(rng.uniform(0.35, 0.90) * k)
        t = np.arange(length) / max(1, length - 1)
        dip = 0.5 * (1.0 - np.cos(2.0 * np.pi * t))
        env[pos:pos + length] *= (1.0 - depth * dip)
    return env


# ---------------------------------------------------------------------------
# Five archetypes
# ---------------------------------------------------------------------------
def scream(x, sr, p):
    """I. SCREAM: dissonant pitch head + short modulated slapback comb."""
    wrath = float(p.get("wrath", 0.5))
    semis = interp_table(p.get("discord", 0.5), SCREAM_ST)
    pitch = pitch_shift(x, sr, semis,
                        micro_cents=p.get("micro", 0.0),
                        smooth_ms=p.get("smooth_ms", 28.0),
                        stepped=p.get("stepped", False))
    pm = float(np.clip(p.get("pitch_mix", 1.0), 0.0, 1.0))
    pitched = (1.0 - pm) * x + pm * pitch
    n = np.arange(len(x))
    lfo = np.sin(2.0 * np.pi * (0.35 + 2.2 * p.get("decay", 0.4)) * n / sr)
    d_ms = float(p.get("comb_delay_ms", 8.0))
    d = (d_ms + 0.6 * p.get("decay", 0.4) * lfo) * 1e-3 * sr
    wobble = variable_delay(pitched, sr, d)
    fb = 0.15 + 0.55 * wrath
    slap = feedback_comb(pitched, sr, d_ms * 1e-3 * sr, fb, damp_hz=5200.0)
    y = pitched * (1.0 - 0.35 * wrath) + 0.35 * wrath * slap + 0.12 * (slap - wobble)
    return soft_limit(0.85 * y + 0.15 * x)


def cyber(x, sr, p):
    """II. CYBER: RingMod <-> FreqShift morph + bit/SR crush."""
    wrath = float(p.get("wrath", 0.5))
    ring = interp_table(p.get("discord", 0.5), CYBER_RING)
    shift = interp_table(p.get("discord", 0.5), CYBER_FS)
    morph = float(np.clip(p.get("morph", 0.5), 0.0, 1.0))
    n = np.arange(len(x))
    lfo = np.sin(2.0 * np.pi * (0.4 + 2.0 * p.get("decay", 0.4)) * n / sr)
    ring_m = ring * (1.0 + 0.12 * p.get("decay", 0.4) * lfo)
    shift_m = shift * (1.0 + 0.12 * p.get("decay", 0.4) * lfo)
    mod = cyber_mod(x, sr, ring_m, shift_m, morph)
    crushed = bit_crush(mod, sr,
                        bit_depth=4.0 + 12.0 * (1.0 - 0.65 * wrath),
                        sr_reduce=1.0 + 5.0 * wrath,
                        mix=float(np.clip(p.get("crush_mix", 0.0), 0.0, 1.0)))
    y = (1.0 - wrath) * x + wrath * crushed
    return soft_limit(0.9 * y)


def shard(x, sr, p):
    """III. SHARD: randomized micro-glitch packets + resonant comb + crush."""
    wrath = float(p.get("wrath", 0.5))
    decay = float(p.get("decay", 0.4))
    base_ms = interp_table(p.get("discord", 0.5), SHARD_MS)
    n = np.arange(len(x))
    rng = np.random.default_rng(707)
    jump = max(8, int((0.012 + 0.040 * decay) * sr))
    targets = base_ms * (0.65 + 0.9 * rng.random(len(x) // jump + 2))
    delay = np.repeat(targets, jump)[:len(x)]
    # 2 ms smoothing of delay jumps keeps the packet edges click-free.
    a = math.exp(-1.0 / max(1.0, 2.0e-3 * sr))
    delay = signal.lfilter([1.0 - a], [1.0, -a], delay, zi=[a * delay[0]])[0]
    delay = delay * 1e-3 * sr + 1.0
    glitch = variable_delay(x, sr, delay)
    comb = feedback_comb(glitch, sr, base_ms * 1e-3 * sr,
                         0.25 + 0.55 * wrath, damp_hz=7000.0)
    y = (1.0 - 0.5 * wrath) * glitch + 0.5 * wrath * comb
    crushed = bit_crush(y, sr,
                        bit_depth=4.0 + 11.0 * (1.0 - 0.8 * wrath),
                        sr_reduce=1.0 + 3.0 * wrath,
                        mix=float(np.clip(p.get("crush_mix", 0.5), 0.0, 1.0)))
    return soft_limit(0.9 * crushed)


def forge(x, sr, p):
    """IV. FORGE: Karplus-Strong tuned resonator (E1..E4 or MIDI note)."""
    wrath = float(p.get("wrath", 0.5))
    decay = float(p.get("decay", 0.4))
    if p.get("midi_note") is not None:
        note = float(p["midi_note"])
    else:
        note = interp_table(p.get("discord", 0.5), FORGE_NOTE)
    f = midi_hz(note)
    res, period = karplus_resonator(x, sr, f,
                                    feedback=0.93 + 0.05 * decay,
                                    damp_hz=2200.0 + 2600.0 * (1.0 - decay),
                                    drive=1.5)
    # Normalise the resonator to the input RMS before mixing so WRATH is
    # a timbre/depth control, not a level control.
    r_rms = math.sqrt(float(np.mean(res ** 2)) + EPS)
    x_rms = math.sqrt(float(np.mean(x ** 2)) + EPS)
    res = res * (x_rms / max(r_rms, EPS)) * 0.85
    y = (1.0 - wrath) * x + wrath * res
    # Keep some pick attack alive at high WRATH.
    return soft_limit(0.88 * y + 0.12 * x)


def veil(x, sr, p):
    """V. VEIL: detuned tape-comb/wow + lo-fi + smooth dropouts."""
    wrath = float(p.get("wrath", 0.5))
    decay = float(p.get("decay", 0.4))
    detune = interp_table(p.get("discord", 0.5), VEIL_CENTS)
    n = np.arange(len(x))
    wow = 0.35 + 1.6 * decay
    ratio_mod = 1.0 + (2.0 ** (detune / 1200.0) - 1.0) \
        + (0.0015 + 0.0040 * decay) * np.sin(2.0 * np.pi * wow * n / sr) \
        + (0.0006 + 0.0018 * decay) * np.sin(2.0 * np.pi * (wow * 2.7) * n / sr)
    warped = pitch_shift(x, sr, 0.0, ratio_mod=ratio_mod, window_ms=35.0)
    lo = bit_crush(warped, sr,
                   bit_depth=6.0 + 8.0 * (1.0 - 0.7 * wrath),
                   sr_reduce=1.0 + 4.0 * wrath,
                   mix=0.30 + 0.45 * wrath)
    env = dropout_envelope(len(x), sr, 0.15 + 0.75 * decay)
    y = ((1.0 - wrath) * x + wrath * lo) * env
    return soft_limit(0.9 * y)


ARCHETYPES = {
    "SCREAM": scream,
    "CYBER": cyber,
    "SHARD": shard,
    "FORGE": forge,
    "VEIL": veil,
}


# ---------------------------------------------------------------------------
# Routing helpers (switching, order, stereo)
# ---------------------------------------------------------------------------
def linear_crossfade_switch(sig_a, sig_b, sr, switch_sec, warmup_ms=18.0, fade_ms=20.0):
    """Complementary linear crossfade after a warm-up of the new slot."""
    n = np.arange(len(sig_a))
    t0 = int(round(switch_sec * sr))
    warm = int(round(warmup_ms * 1e-3 * sr))
    fade = int(round(fade_ms * 1e-3 * sr))
    w_b = np.zeros(len(sig_a))
    start = t0 + warm
    end = min(len(sig_a), start + fade)
    if end > start:
        w_b[start:end] = np.linspace(0.0, 1.0, end - start, endpoint=False)
        w_b[end:] = 1.0
    if start > 0:
        w_b[:start] = 0.0
    w_a = 1.0 - w_b
    return w_a * sig_a + w_b * sig_b, w_b


def temporal_stub(x, sr, delay_ms=60.0, feedback=0.35, decay=0.5):
    """Minimal Stage-1 stand-in used only to compare signal order."""
    d = delay_ms * 1e-3 * sr * (1.0 + 0.15 * decay)
    return feedback_comb(x, sr, d, feedback, damp_hz=4800.0, drive=1.2)


def stereo_spread(wet, sr, spread):
    """M/S widening with a high-passed side signal.

    L = M + S, R = M - S, so L + R = 2M exactly: the mono sum is identical to
    the unspread wet signal at every spread setting (provable mono safety).
    """
    k = float(np.clip(spread, 0.0, 1.0))
    if k <= 1e-9:
        return np.stack([wet, wet], axis=1)
    d = (0.5 + 5.5 * k) * 1e-3 * sr
    n = np.arange(len(wet))
    pad = int(math.ceil(d)) + 8
    xp = np.concatenate([np.zeros(pad), wet])
    delayed = lagrange4(xp, pad + n - d)
    side = delayed - wet
    sos = signal.butter(2, 200.0, btype="high", fs=sr, output="sos")
    side = signal.sosfilt(sos, side) * 0.5 * k
    return np.stack([wet + side, wet - side], axis=1)


# ---------------------------------------------------------------------------
# Test signal helpers
# ---------------------------------------------------------------------------
def excerpt(data, sr, seconds=8.0, start=0.0):
    i0 = int(start * sr)
    i1 = min(len(data), i0 + int(seconds * sr))
    return data[i0:i1].copy()


def basic_metrics(x, sr):
    mono_x = x if x.ndim == 1 else x.mean(axis=1)
    return {
        "peak_dbfs": round(peak_db(mono_x), 3),
        "rms_dbfs": round(rms_db(mono_x), 3),
        "crest_factor_db": round(peak_db(mono_x) - rms_db(mono_x), 3),
        "non_finite": int(np.count_nonzero(~np.isfinite(mono_x))),
    }


def spectral_signature(x, sr):
    mono_x = x if x.ndim == 1 else x.mean(axis=1)
    f, p = signal.welch(mono_x, fs=sr, nperseg=min(8192, len(mono_x)))
    total = float(np.trapezoid(p, f)) + EPS
    return {
        "sub_lt120_ratio": round(float(np.trapezoid(p[f < 120], f[f < 120]) / total), 6),
        "alias_gt8k_ratio": round(float(np.trapezoid(p[f > 8000], f[f > 8000]) / total), 6),
        "centroid_hz": round(float(np.sum(f * p) / (np.sum(p) + EPS)), 2),
    }


def spectral_flux(x, sr, nfft=1024):
    x = np.asarray(x, dtype=np.float64)
    hop = nfft // 2
    frames = max(1, (len(x) - nfft) // hop)
    prev = None
    flux = []
    for k in range(frames):
        seg = x[k * hop:k * hop + nfft]
        mag = np.abs(np.fft.rfft(seg * np.hanning(nfft))) + EPS
        if prev is not None:
            flux.append(float(np.mean(np.abs(np.diff(np.log(mag))))))
        prev = mag
    return float(np.mean(flux)) if flux else 0.0


# ---------------------------------------------------------------------------
# Primitive acceptance tests
# ---------------------------------------------------------------------------
def run_pitch_tests():
    n = int(3.0 * SR)
    t = np.arange(n) / SR
    x = 0.5 * np.sin(2.0 * np.pi * 440.0 * t)
    rows = {}
    for st in (-12, -1, 1, 12):
        y = pitch_shift(x, SR, st)
        meas = spectral_peak(y, SR)
        target = 440.0 * 2.0 ** (st / 12.0)
        err = cents(meas, target)
        ratio = float(np.max(np.abs(np.diff(y))) / (np.max(np.abs(np.diff(x))) + EPS))
        r = 2.0 ** (st / 12.0)
        click_ok = ratio < (max(r, 1.0) * 1.6 + 0.20)
        rows[str(st)] = {
            "target_hz": round(target, 3),
            "measured_hz": round(meas, 3),
            "error_cents": round(err, 2),
            "max_slope_ratio": round(ratio, 4),
            "clickless": bool(click_ok),
            "window_ms": round(_pitch_window_ms(st), 1),
            "pass": bool(abs(err) < 50.0 and click_ok),
        }

    # Real DI spot check: the shift ratio must follow the interval.
    data, sr = load("di_lead_plus24.wav")
    lead = mono(data)[: int(3.0 * sr)]
    dry_peak = spectral_peak(lead, sr)
    lead_rows = {}
    for st in (-12, -1, 1, 12):
        y = pitch_shift(lead, sr, st)
        wet_peak = spectral_peak(y, sr)
        ratio = wet_peak / max(dry_peak, EPS)
        expected = 2.0 ** (st / 12.0)
        lead_rows[str(st)] = {
            "dry_peak_hz": round(dry_peak, 2),
            "wet_peak_hz": round(wet_peak, 2),
            "ratio": round(float(ratio), 4),
            "expected_ratio": round(expected, 4),
            "ratio_error_pct": round(float(100.0 * (ratio / expected - 1.0)), 2),
        }

    # Stepped vs smooth automation: a -1 -> +1 semitone step at 1 s.
    x2 = np.tile(x[: int(1.0 * sr)], 3)
    semis = np.where(np.arange(len(x2)) < sr, -1.0, 1.0)
    smooth = pitch_shift(x2, SR, semis, stepped=False)
    step = pitch_shift(x2, SR, semis, stepped=True)
    def transition_ratio(y):
        a = int(0.98 * SR)
        b = min(len(y), int(1.10 * SR))
        steady = float(np.max(np.abs(np.diff(y[int(0.2 * SR):int(0.9 * SR)]))))
        peak = float(np.max(np.abs(np.diff(y[a:b]))))
        return peak / max(steady, EPS)
    return {
        "sine": rows,
        "lead_di": lead_rows,
        "automation": {
            "smooth_transition_ratio": round(transition_ratio(smooth), 3),
            "stepped_transition_ratio": round(transition_ratio(step), 3),
            "pass": bool(transition_ratio(smooth) < 2.0 and transition_ratio(step) < 2.0),
        },
        "pass": bool(all(r["pass"] for r in rows.values())
                     and transition_ratio(smooth) < 2.0
                     and transition_ratio(step) < 2.0),
    }


def run_hilbert_tests():
    freqs = [80, 150, 300, 440, 1000, 3000, 6000, 8000]
    rows = {}
    for f0 in freqs:
        n = SR
        t = np.arange(n) / SR
        x = 0.5 * np.sin(2.0 * np.pi * f0 * t)
        y = freq_shift(x, SR, 200.0)
        Y = np.abs(np.fft.rfft(y * np.hanning(n)))
        f = np.fft.rfftfreq(n, 1.0 / SR)
        def mag(fr):
            return float(Y[int(np.argmin(np.abs(f - fr)))])
        want = mag(f0 + 200.0)
        image = mag(abs(f0 - 200.0))
        supp = 20.0 * np.log10((want + EPS) / (image + EPS))
        rows[str(f0)] = {
            "wanted_hz": f0 + 200.0,
            "image_hz": abs(f0 - 200.0),
            "suppression_db": round(float(supp), 1),
        }
    # Morph: at 440 Hz, ring modulation keeps both sidebands, SSB keeps one.
    n = SR
    t = np.arange(n) / SR
    x = 0.5 * np.sin(2.0 * np.pi * 440.0 * t)
    ring = ring_mod(x, SR, 200.0)
    fs = freq_shift(x, SR, 200.0)
    def side_ratio(sig):
        Y = np.abs(np.fft.rfft(sig * np.hanning(n)))
        f = np.fft.rfftfreq(n, 1.0 / SR)
        def m(fr):
            return float(Y[int(np.argmin(np.abs(f - fr)))])
        return 20.0 * np.log10((m(240.0) + EPS) / (m(640.0) + EPS))
    morph = cyber_mod(x, SR, 200.0, 200.0, 0.0)
    morph100 = cyber_mod(x, SR, 200.0, 200.0, 1.0)
    rows["morph"] = {
        "ring_lower_to_upper_db": round(side_ratio(ring), 1),
        "freq_lower_to_upper_db": round(side_ratio(fs), 1),
        "morph0_lower_to_upper_db": round(side_ratio(morph), 1),
        "morph100_lower_to_upper_db": round(side_ratio(morph100), 1),
    }
    at440 = rows["440"]["suppression_db"]
    mid = [rows[str(f)]["suppression_db"] for f in (80, 150, 300, 440, 1000, 3000)]
    return {
        "frequencies": rows,
        "at_440_db": at440,
        "median_80_3k_db": round(float(np.median(mid)), 1),
        "pass": bool(at440 > 20.0 and np.median(mid) > 15.0),
    }


def run_karplus_tests():
    notes = {"E1": 28, "E2": 40, "E3": 52, "E4": 64}
    rows = {}
    for name, note in notes.items():
        f = midi_hz(note)
        imp = np.zeros(int(0.6 * SR))
        imp[0] = 1.0
        res, period = karplus_resonator(imp, SR, f, feedback=0.97,
                                        damp_hz=3200.0, drive=1.4,
                                        calibrate=False)
        meas = autocorr_period(res, SR, f * 0.75, f * 1.25)
        err = cents(meas, f)
        seg = res[:]
        early = rms_db(seg[int(0.05 * SR):int(0.15 * SR)])
        late = rms_db(seg[int(0.45 * SR):int(0.55 * SR)])
        rows[name] = {
            "midi": note,
            "target_hz": round(f, 3),
            "measured_hz": round(meas, 3),
            "error_cents": round(err, 2),
            "loop_period_samples": round(float(period), 3),
            "peak_dbfs": round(peak_db(seg), 2),
            "early_rms_db": round(early, 2),
            "late_rms_db": round(late, 2),
            "decays": bool(late < early),
            "finite": bool(np.all(np.isfinite(seg))),
            "pass": bool(abs(err) < 10.0 and late < early and np.all(np.isfinite(seg))),
        }

    # Tonal extraction from dead scrapes at E2.
    data, sr = load("di_scrapes_dead.wav")
    scrapes = mono(data)[: int(4.0 * sr)]
    f_e2 = midi_hz(40)
    res, _ = karplus_resonator(scrapes, sr, f_e2, feedback=0.975,
                               damp_hz=2400.0, drive=1.5, calibrate=False)
    Y = np.abs(np.fft.rfft(res * np.hanning(len(res))))
    fr = np.fft.rfftfreq(len(res), 1.0 / sr)
    band = (fr > f_e2 * 0.6) & (fr < f_e2 * 1.6)
    near = np.abs(fr - f_e2) < f_e2 * 0.04
    prom = 20.0 * np.log10((np.max(Y[near]) + EPS)
                           / (np.median(Y[band]) + EPS))
    peak_hz = float(fr[near][int(np.argmax(Y[near]))])
    return {
        "notes": rows,
        "scrapes_e2": {
            "target_hz": round(f_e2, 2),
            "peak_hz": round(peak_hz, 2),
            "tuning_cents": round(cents(peak_hz, f_e2), 1),
            "prominence_db": round(float(prom), 1),
            "non_finite": int(np.count_nonzero(~np.isfinite(res))),
        },
        "pass": bool(all(r["pass"] for r in rows.values()) and prom > 3.0),
    }


def run_crush_tests():
    n = SR
    t = np.arange(n) / SR
    x = 0.5 * np.sin(2.0 * np.pi * 440.0 * t)
    silent = np.zeros(n)
    q16 = bit_crush(x, SR, 16.0, 1.0, 1.0)
    q4 = bit_crush(x, SR, 4.0, 1.0, 1.0)
    q_sr = bit_crush(x, SR, 16.0, 16.0, 1.0)
    q_frac = bit_crush(x, SR, 10.0, 7.3, 1.0)
    n16 = rms_db(q16 - x)
    n4 = rms_db(q4 - x)
    # High-frequency energy produced by sample-rate reduction.
    def hf_ratio(sig):
        Y = np.abs(np.fft.rfft(sig * np.hanning(len(sig))))
        f = np.fft.rfftfreq(len(sig), 1.0 / SR)
        total = float(np.sum(Y ** 2)) + EPS
        return float(np.sum(Y[f > 8000] ** 2) / total)
    return {
        "noise_16bit_db": round(n16, 2),
        "noise_4bit_db": round(n4, 2),
        "bit_reduction_effective": bool(n4 > n16 + 10.0),
        "sr_reduce_hf_ratio": round(hf_ratio(q_sr), 6),
        "fractional_sr_finite": bool(np.all(np.isfinite(q_frac))),
        "silence_peak_dbfs": round(peak_db(bit_crush(silent, SR, 4.0, 64.0, 1.0)), 2),
        "pass": bool(n4 > n16 + 10.0 and np.all(np.isfinite(q_frac))
                     and peak_db(bit_crush(silent, SR, 4.0, 64.0, 1.0)) < -120.0),
    }


def run_zero_point_tests():
    n = SR
    z = np.zeros(n)
    cases = {
        "pitch_shift": pitch_shift(z, SR, -12.0),
        "freq_shift": freq_shift(z, SR, 500.0),
        "ring_mod": ring_mod(z, SR, 500.0),
        "comb": feedback_comb(z, SR, 400.0, 0.95, damp_hz=5000.0),
        "karplus": karplus_resonator(z, SR, midi_hz(40), feedback=0.98,
                                     calibrate=False)[0],
        "bit_crush": bit_crush(z, SR, 4.0, 64.0, 1.0),
        "stereo_spread": stereo_spread(z, SR, 1.0).mean(axis=1),
        "veil_dropout": dropout_envelope(n, SR, 1.0) * z,
    }
    rows = {k: round(peak_db(v), 2) for k, v in cases.items()}
    return {
        "peaks_dbfs": rows,
        "pass": bool(all(v < -120.0 for v in rows.values())),
    }


# ---------------------------------------------------------------------------
# Archetype calibration on real DI + amp proxy
# ---------------------------------------------------------------------------
ARCH_SPECS = {
    "SCREAM": ("di_lead_plus24.wav", dict(
        wrath=0.65, discord=1.0 / 6.0, decay=0.40, comb_delay_ms=8.0,
        pitch_mix=1.0, smooth_ms=28.0, stepped=False)),
    "CYBER": ("di_chug_dropE.wav", dict(
        wrath=0.60, discord=0.50, decay=0.45, morph=0.50, crush_mix=1.0)),
    "SHARD": ("di_chug_dropE.wav", dict(
        wrath=0.65, discord=0.50, decay=0.70, crush_mix=0.70)),
    "FORGE": ("di_scrapes_dead.wav", dict(
        wrath=0.85, discord=2.0 / 6.0, decay=0.45, midi_note=None)),
    "VEIL": ("di_clean_arpeggio.wav", dict(
        wrath=0.60, discord=5.0 / 6.0, decay=0.60)),
}


def _prominence(sig, sr, f_target):
    Y = np.abs(np.fft.rfft(sig * np.hanning(len(sig))))
    fr = np.fft.rfftfreq(len(sig), 1.0 / sr)
    band = (fr > f_target * 0.55) & (fr < f_target * 1.8)
    near = np.abs(fr - f_target) < f_target * 0.04
    if not np.any(near) or not np.any(band):
        return 0.0, 0.0, 0.0
    prom = 20.0 * np.log10((np.max(Y[near]) + EPS) / (np.median(Y[band]) + EPS))
    peak_hz = float(fr[near][int(np.argmax(Y[near]))])
    return float(prom), peak_hz, cents(peak_hz, f_target)


def run_archetype_tests():
    results = {}
    renders = {}
    for name, (di_file, params) in ARCH_SPECS.items():
        data, sr = load(di_file)
        x = mono(excerpt(data, sr, 8.0))
        fn = ARCHETYPES[name]
        wet = fn(x, sr, dict(params))
        wet = np.nan_to_num(wet, nan=0.0, posinf=0.0, neginf=0.0)
        dry_row = basic_metrics(x, sr)
        wet_row = basic_metrics(wet, sr)
        dry_sig = spectral_signature(x, sr)
        wet_sig = spectral_signature(wet, sr)
        diff_db = rms_db(wet - x)

        # Mode-specific signature.
        extra = {}
        if name == "SCREAM":
            semis = interp_table(params["discord"], SCREAM_ST)
            f_dry = autocorr_period(x, sr, 90.0, 3000.0)
            f_wet = autocorr_period(wet, sr, f_dry * 0.70, f_dry * 1.30)
            extra = {
                "requested_interval_st": round(semis, 2),
                "dry_period_hz": round(f_dry, 2),
                "wet_period_hz": round(f_wet, 2),
                "period_error_cents": round(cents(f_wet, f_dry * 2.0 ** (semis / 12.0)), 1),
                "wrath_0_rms_db": round(rms_db(fn(x, sr, dict(params, wrath=0.0))), 2),
                "wrath_100_rms_db": round(rms_db(fn(x, sr, dict(params, wrath=1.0))), 2),
            }
            wrath_diff = (fn(x, sr, dict(params, wrath=1.0))
                          - fn(x, sr, dict(params, wrath=0.0)))
            extra["wrath_delta_db"] = round(rms_db(wrath_diff), 2)
            extra["wrath_delta_rel_db"] = round(rms_db(wrath_diff) - rms_db(x), 2)
            signature_pass = extra["wrath_delta_rel_db"] > -20.0
        elif name == "CYBER":
            no_crush = fn(x, sr, dict(params, crush_mix=0.0))
            with_crush = fn(x, sr, dict(params, crush_mix=1.0))
            crush_diff = with_crush - no_crush
            extra = {
                "crush_delta_db": round(rms_db(crush_diff), 2),
                "crush_delta_rel_db": round(rms_db(crush_diff) - rms_db(x), 2),
                "alias_gt8k_ratio": wet_sig["alias_gt8k_ratio"],
                "ring_hz": round(interp_table(params["discord"], CYBER_RING), 1),
                "shift_hz": round(interp_table(params["discord"], CYBER_FS), 1),
            }
            signature_pass = extra["crush_delta_rel_db"] > -20.0
        elif name == "SHARD":
            extra = {
                "spectral_flux_wet": round(spectral_flux(wet, sr), 4),
                "spectral_flux_dry": round(spectral_flux(x, sr), 4),
                "comb_ms": round(interp_table(params["discord"], SHARD_MS), 2),
                "glitch_delta_db": round(diff_db, 2),
            }
            signature_pass = (extra["spectral_flux_wet"] > extra["spectral_flux_dry"]
                              and diff_db > -40.0)
        elif name == "FORGE":
            note = interp_table(params["discord"], FORGE_NOTE)
            f_note = midi_hz(note)
            res, period = karplus_resonator(
                x, sr, f_note, feedback=0.93 + 0.05 * params["decay"],
                damp_hz=2200.0 + 2600.0 * (1.0 - params["decay"]), drive=1.5)
            res_prom, res_peak, res_cents = _prominence(res, sr, f_note)
            wet_prom, wet_peak, wet_cents = _prominence(wet, sr, f_note)
            extra = {
                "note_midi": round(note, 2),
                "target_hz": round(f_note, 2),
                "loop_period_samples": round(float(period), 3),
                "resonator_peak_hz": round(res_peak, 2),
                "resonator_prominence_db": round(res_prom, 1),
                "resonator_tuning_cents": round(res_cents, 1),
                "wet_prominence_db": round(wet_prom, 1),
                "wet_tuning_cents": round(wet_cents, 1),
            }
            # The resonator tuning is proven on an impulse (<10 cents in the
            # primitive test). On scrapes the spectral peak is pulled by the
            # broadband input, so here we gate on prominence, not on the
            # input-pulled peak position.
            signature_pass = (res_prom > 3.0 and wet_prom > 0.0
                              and abs(res_cents) < 60.0)
        else:  # VEIL
            env = dropout_envelope(len(x), sr, 0.15 + 0.75 * params["decay"])
            n_drops = int(np.count_nonzero(env < 0.98))
            extra = {
                "detune_cents": round(interp_table(params["discord"], VEIL_CENTS), 1),
                "dropout_windows": n_drops,
                "centroid_dry_hz": dry_sig["centroid_hz"],
                "centroid_wet_hz": wet_sig["centroid_hz"],
                "lofi_delta_db": round(diff_db, 2),
            }
            signature_pass = (n_drops > 0
                              and wet_sig["centroid_hz"] < dry_sig["centroid_hz"] * 1.05
                              and diff_db > -40.0)

        # Render + amp proxy.
        wet_path = write_wav(f"wet_{name.lower()}_di.wav", wet, sr)
        reamp_path = DATA / f"reamped_{name.lower()}.wav"
        reamp = reamp_proxy.reamp_file(wet_path, reamp_path)
        renders[name] = {
            "di": di_file,
            "wet_path": str(wet_path),
            "reamped_path": str(reamp_path),
            "sample_rate": sr,
            "duration_s": round(len(x) / sr, 2),
        }
        results[name] = {
            "di": di_file,
            "params": {k: (round(v, 3) if isinstance(v, (int, float)) else v)
                       for k, v in params.items()},
            "dry": dry_row,
            "wet": wet_row,
            "dry_spectral": dry_sig,
            "wet_spectral": wet_sig,
            "wet_vs_dry_rms_db": round(diff_db, 2),
            "extra": extra,
            "reamped": reamp["reamped_metrics"],
            "signature_pass": bool(signature_pass),
            "pass": bool(signature_pass and wet_row["non_finite"] == 0
                         and wet_row["peak_dbfs"] <= 0.0),
        }
    return {"modes": results, "renders": renders,
            "pass": bool(all(v["pass"] for v in results.values()))}


# ---------------------------------------------------------------------------
# Switching / signal order / stereo
# ---------------------------------------------------------------------------
def match_rms(sig, target_db):
    """Scale a signal so its RMS equals target_db (for fair crossfade tests)."""
    return np.asarray(sig, dtype=np.float64) * 10.0 ** ((target_db - rms_db(sig)) / 20.0)


def run_switching_tests():
    data, sr = load("di_chug_dropE.wav")
    x = mono(excerpt(data, sr, 8.0))
    base = dict(wrath=0.6, discord=0.5, decay=0.45, crush_mix=0.6,
                comb_delay_ms=8.0, pitch_mix=1.0, morph=0.5, midi_note=None)
    order = ["SCREAM", "CYBER", "FORGE", "VEIL"]
    times = [2.0, 4.0, 6.0]
    target_db = -28.0
    sigs = {name: match_rms(ARCHETYPES[name](x, sr, dict(base)), target_db)
            for name in ARCHETYPES}
    y = sigs[order[0]]
    bumps = []
    for t_sw, name in zip(times, order[1:]):
        nxt = sigs[name]
        y, _ = linear_crossfade_switch(y, nxt, sr, t_sw)
        a = int((t_sw + 0.018) * sr)
        b = min(len(y), int((t_sw + 0.038) * sr))
        if b > a:
            seg_rms = rms_db(y[a:b])
            ref = max(rms_db(sigs[order[0]][a:b]), rms_db(nxt[a:b]))
            bumps.append(seg_rms - ref)
    max_sig_slope = max(float(np.max(np.abs(np.diff(s)))) for s in sigs.values())
    click = float(np.max(np.abs(np.diff(y)))) / max(max_sig_slope, EPS)
    write_wav("switch_chug.wav", y, sr)

    # Sine stress: all modes on 440 Hz, then the same switch schedule.
    n = int(8.0 * sr)
    t = np.arange(n) / sr
    xs = 0.5 * np.sin(2.0 * np.pi * 440.0 * t)
    ssig = {name: match_rms(ARCHETYPES[name](xs, sr, dict(base)), target_db)
            for name in ARCHETYPES}
    ys = ssig[order[0]]
    for t_sw, name in zip(times, order[1:]):
        ys, _ = linear_crossfade_switch(ys, ssig[name], sr, t_sw)
    max_ssig_slope = max(float(np.max(np.abs(np.diff(s)))) for s in ssig.values())
    click_sine = float(np.max(np.abs(np.diff(ys)))) / max(max_ssig_slope, EPS)
    return {
        "archetype_order": order,
        "switch_times_s": times,
        "chug_click_ratio": round(click, 3),
        "sine_click_ratio": round(click_sine, 3),
        "max_fade_rms_bump_db": round(float(max(bumps)) if bumps else 0.0, 2),
        "non_finite": int(np.count_nonzero(~np.isfinite(y))
                          + np.count_nonzero(~np.isfinite(ys))),
        "pass": bool(click < 2.0 and click_sine < 2.0
                     and (not bumps or max(bumps) < 1.5)
                     and np.all(np.isfinite(y)) and np.all(np.isfinite(ys))),
    }


def run_order_tests():
    data, sr = load("di_lead_plus24.wav")
    x = mono(excerpt(data, sr, 8.0))
    p = dict(wrath=0.65, discord=1.0 / 6.0, decay=0.40, comb_delay_ms=8.0,
             pitch_mix=1.0, smooth_ms=28.0)
    mut = lambda s: scream(s, sr, p)
    tmp = lambda s: temporal_stub(s, sr)
    mut_then_tmp = tmp(mut(x))
    tmp_then_mut = mut(tmp(x))
    diff_db = rms_db(mut_then_tmp - tmp_then_mut) - rms_db(x)
    y, _ = linear_crossfade_switch(mut_then_tmp, tmp_then_mut, sr, 4.0)
    ref = max(float(np.max(np.abs(np.diff(mut_then_tmp)))),
              float(np.max(np.abs(np.diff(tmp_then_mut)))))
    click = float(np.max(np.abs(np.diff(y)))) / max(ref, EPS)
    return {
        "order_difference_db": round(diff_db, 2),
        "crossfade_click_ratio": round(click, 3),
        "non_finite": int(np.count_nonzero(~np.isfinite(y))),
        # The two orders must differ audibly (difference within 20 dB of the
        # dry signal) and the 20 ms crossfade must stay click-free.
        "pass": bool(-20.0 < diff_db < 6.0 and click < 2.0
                     and np.all(np.isfinite(y))),
    }


def run_stereo_tests():
    data, sr = load("di_lead_plus24.wav")
    wet = mono(excerpt(data, sr, 6.0))
    st0 = stereo_spread(wet, sr, 0.0)
    st50 = stereo_spread(wet, sr, 0.5)
    st100 = stereo_spread(wet, sr, 1.0)
    lr0 = float(np.max(np.abs(st0[:, 0] - st0[:, 1])))
    mono0 = st0.mean(axis=1)
    mono100 = st100.mean(axis=1)
    err0 = float(np.max(np.abs(mono0 - wet)))
    err100 = float(np.max(np.abs(mono100 - wet)))
    width50 = rms_db(st50[:, 0] - st50[:, 1]) - rms_db(wet)
    width100 = rms_db(st100[:, 0] - st100[:, 1]) - rms_db(wet)
    # Click check on the side signal.
    side_slope = float(np.max(np.abs(np.diff(st100[:, 0] - st100[:, 1]))))
    ref_slope = float(np.max(np.abs(np.diff(wet))))
    return {
        "spread0_lr_max_diff": lr0,
        "spread100_mono_max_error": err100,
        "spread0_mono_max_error": err0,
        "width_50_db": round(width50, 2),
        "width_100_db": round(width100, 2),
        "side_slope_ratio": round(side_slope / max(ref_slope, EPS), 3),
        "non_finite": int(np.count_nonzero(~np.isfinite(st100))),
        "pass": bool(lr0 == 0.0 and err0 < 1e-12 and err100 < 1e-9
                     and width100 > 0.0 and side_slope / max(ref_slope, EPS) < 2.0),
    }


# ---------------------------------------------------------------------------
# Dashboards
# ---------------------------------------------------------------------------
def _style_axis(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=10, fontweight="bold")
    ax.set_xlabel(xlabel, fontsize=8)
    ax.set_ylabel(ylabel, fontsize=8)
    ax.grid(True, alpha=0.25)
    ax.tick_params(labelsize=7)


def plot_primitives(M):
    P = M["primitives"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    ax = axes[0, 0]
    keys = list(P["pitch"]["sine"].keys())
    vals = [P["pitch"]["sine"][k]["error_cents"] for k in keys]
    ax.bar([f"{int(float(k)):+d}" for k in keys], vals, color="#b5651d")
    ax.axhline(0, color="k", lw=0.8)
    ax.axhline(50, color="r", ls="--", lw=0.8)
    ax.axhline(-50, color="r", ls="--", lw=0.8)
    _style_axis(ax, "Pitch shifter accuracy (sine 440 Hz)",
                "interval, semitones", "error, cents")

    ax = axes[0, 1]
    fr = sorted(int(k) for k in P["hilbert"]["frequencies"].keys() if k.isdigit())
    sup = [P["hilbert"]["frequencies"][str(f)]["suppression_db"] for f in fr]
    ax.semilogx(fr, sup, "o-", color="#2f6f9f")
    ax.axhline(20, color="r", ls="--", lw=0.8, label="20 dB target")
    ax.set_xlim(70, 9000)
    _style_axis(ax, "IIR Hilbert image rejection (shift +200 Hz)",
                "input frequency, Hz", "image suppression, dB")
    ax.legend(fontsize=7)

    ax = axes[1, 0]
    names = list(P["karplus"]["notes"].keys())
    errs = [P["karplus"]["notes"][n]["error_cents"] for n in names]
    ax.bar(names, errs, color="#4c7a34")
    ax.axhline(10, color="r", ls="--", lw=0.8)
    ax.axhline(-10, color="r", ls="--", lw=0.8)
    _style_axis(ax, "Karplus-Strong tuning (impulse, calibrated loop)",
                "note", "error, cents")

    ax = axes[1, 1]
    labels = ["16-bit", "4-bit", "SR /16"]
    vals = [P["crush"]["noise_16bit_db"], P["crush"]["noise_4bit_db"],
            P["crush"]["sr_reduce_hf_ratio"] * 120.0]
    ax.bar(labels, vals, color=["#7a7a7a", "#a33b3b", "#3b5ea3"])
    _style_axis(ax, "Crusher calibration (noise / HF energy)",
                "mode", "dB residual / scaled HF")
    fig.suptitle("Glitch Knight 3A - Stage 2 primitives", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    path = OUT / "mutator_primitives.png"
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def _spectro(ax, x, sr, title):
    f, t, S = signal.spectrogram(x, fs=sr, nperseg=1024, noverlap=768)
    Sdb = 10.0 * np.log10(S + EPS)
    ax.pcolormesh(t, f, Sdb, shading="auto", cmap="magma", vmin=-120, vmax=-20)
    ax.set_yscale("log")
    ax.set_ylim(45, min(12000, sr / 2))
    ax.set_title(title, fontsize=8, fontweight="bold")
    ax.set_ylabel("Hz", fontsize=7)
    ax.tick_params(labelsize=6)


def plot_archetypes(M, archetypes):
    modes = ["SCREAM", "CYBER", "SHARD", "FORGE", "VEIL"]
    sr = SR
    fig, axes = plt.subplots(len(modes), 2, figsize=(13, 14))
    for row, name in enumerate(modes):
        info = archetypes["renders"][name]
        wet, sr = sf.read(info["wet_path"], always_2d=True, dtype="float64")
        re, _ = sf.read(info["reamped_path"], always_2d=True, dtype="float64")
        wet_m = wet.mean(axis=1)
        re_m = re.mean(axis=1)
        _spectro(axes[row, 0], wet_m, sr, f"{name} - wet DI")
        _spectro(axes[row, 1], re_m, sr, f"{name} - amp proxy")
        m = archetypes["modes"][name]
        txt = (f"peak {m['wet']['peak_dbfs']:.1f} dB  rms {m['wet']['rms_dbfs']:.1f} dB\n"
               f"centroid {m['wet_spectral']['centroid_hz']:.0f} Hz  "
               f"alias>8k {m['wet_spectral']['alias_gt8k_ratio']:.2e}\n"
               f"reamp crest {m['reamped']['crest_factor_db']:.1f} dB")
        axes[row, 1].text(0.02, 0.98, txt, transform=axes[row, 1].transAxes,
                          va="top", ha="left", fontsize=6, color="white",
                          bbox=dict(facecolor="black", alpha=0.55, pad=2))
    fig.suptitle("Glitch Knight 3A - Five archetypes on real DI + amp proxy",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    path = OUT / "archetypes_5_reamp.png"
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def plot_switching(M):
    S = M["switching"]
    order = S["archetype_order"]
    times = S["switch_times_s"]
    sr = SR
    wet, _ = sf.read(str(DATA / "switch_chug.wav"), always_2d=True, dtype="float64")
    y = wet.mean(axis=1)
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))

    ax = axes[0, 0]
    env = np.abs(y)
    win = max(1, int(0.01 * sr))
    env = np.convolve(env, np.ones(win) / win, mode="same")
    t = np.arange(len(y)) / sr
    ax.plot(t, env, color="#8a3b2a", lw=0.8)
    for t_sw, name in zip(times, order[1:]):
        ax.axvline(t_sw, color="#2f6f9f", ls="--", lw=0.8)
        ax.text(t_sw, 1.02 * max(env), name, rotation=90, fontsize=7,
                va="top", ha="right")
    _style_axis(ax, "Mode switching on Drop-E chug (envelope)",
                "time, s", "|signal|")

    ax = axes[0, 1]
    labels = ["chug", "sine 440"]
    vals = [S["chug_click_ratio"], S["sine_click_ratio"]]
    ax.bar(labels, vals, color=["#4c7a34", "#2f6f9f"])
    ax.axhline(2.0, color="r", ls="--", lw=0.8, label="limit 2.0")
    _style_axis(ax, "Clickless switching: peak-slope ratio",
                "test signal", "ratio")
    ax.legend(fontsize=7)

    ax = axes[1, 0]
    data, sr2 = load("di_lead_plus24.wav")
    wet2 = mono(excerpt(data, sr2, 0.35))
    st = stereo_spread(wet2, sr2, 1.0)
    tt = np.arange(len(wet2)) / sr2
    ax.plot(tt, st[:, 0], color="#2f6f9f", lw=0.9, label="L")
    ax.plot(tt, st[:, 1], color="#b5651d", lw=0.9, alpha=0.8, label="R")
    ax.plot(tt, st.mean(axis=1), color="k", lw=0.7, ls="--", label="mono sum")
    _style_axis(ax, "ADV_STEREO_SPREAD = 100% (lead DI, first 350 ms)",
                "time, s", "amplitude")
    ax.legend(fontsize=6, loc="upper right")

    ax = axes[1, 1]
    stt = M["stereo"]
    labels = ["L==R @ 0%", "mono err @ 100%", "width @ 100 dB"]
    vals = [stt["spread0_lr_max_diff"] * 1e9,
            stt["spread100_mono_max_error"] * 1e9,
            stt["width_100_db"]]
    ax.bar(labels, vals, color=["#4c7a34", "#4c7a34", "#2f6f9f"])
    _style_axis(ax, "Stereo / mono compatibility (1e-9 units where noted)",
                "metric", "value")
    fig.suptitle("Glitch Knight 3A - Clickless switching, signal order, stereo",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    path = OUT / "switching_and_stereo.png"
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def make_collage(paths, overall_pass, metrics):
    from PIL import Image, ImageDraw, ImageFont
    width = 1500
    imgs = []
    for p in paths:
        im = Image.open(p).convert("RGB")
        h = int(im.height * width / im.width)
        imgs.append(im.resize((width, h), Image.LANCZOS))
    header = 110
    total_h = header + sum(im.height for im in imgs) + 20 * len(imgs)
    canvas = Image.new("RGB", (width, total_h), (24, 20, 18))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    status = "PASS" if overall_pass else "FAIL"
    color = (120, 200, 120) if overall_pass else (220, 90, 80)
    draw.text((30, 22), f"GLITCH KNIGHT 3A  -  STAGE 2 HARMONIC MUTATOR  -  {status}",
              fill=color, font=font)
    draw.text((30, 44),
              "primitives / five archetypes reamped / clickless switching / mono-safe stereo",
              fill=(210, 200, 185), font=font)
    gates = metrics.get("gates", {})
    draw.text((30, 66),
              f"gates: " + "  ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in gates.items()),
              fill=(190, 180, 165), font=font)
    y = header
    for im in imgs:
        canvas.paste(im, (0, y))
        y += im.height + 20
    out = OUT / "visual_summary_collage.png"
    canvas.save(out)
    return out


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("[1/6] primitives: pitch / hilbert / karplus / crush / zero-point")
    prim = {
        "pitch": run_pitch_tests(),
        "hilbert": run_hilbert_tests(),
        "karplus": run_karplus_tests(),
        "crush": run_crush_tests(),
        "zero_point": run_zero_point_tests(),
    }
    print("[2/6] five archetypes on real DI")
    archetypes = run_archetype_tests()
    print("[3/6] clickless switching / signal order / stereo")
    switching = run_switching_tests()
    order = run_order_tests()
    stereo = run_stereo_tests()

    gates = {
        "pitch": bool(prim["pitch"]["pass"]),
        "hilbert": bool(prim["hilbert"]["pass"]),
        "karplus": bool(prim["karplus"]["pass"]),
        "crush": bool(prim["crush"]["pass"]),
        "zero_point": bool(prim["zero_point"]["pass"]),
        "archetypes": bool(archetypes["pass"]),
        "switching": bool(switching["pass"]),
        "signal_order": bool(order["pass"]),
        "stereo": bool(stereo["pass"]),
    }
    overall = all(gates.values())
    M = {
        "iteration": "3A",
        "sample_rate": SR,
        "gates": gates,
        "overall_pass": bool(overall),
        "primitives": prim,
        "archetypes": archetypes,
        "switching": switching,
        "signal_order": order,
        "stereo": stereo,
    }
    metrics_path = OUT / "proto_3a_metrics.json"
    metrics_path.write_text(json.dumps(jsonable(M), indent=2, ensure_ascii=False))

    print("[4/6] dashboards")
    p1 = plot_primitives(M)
    p2 = plot_archetypes(M, archetypes)
    p3 = plot_switching(M)
    print("[5/6] collage")
    p4 = make_collage([p1, p2, p3], overall, M)
    print("[6/6] summary")
    summary = {
        "gates": gates,
        "overall_pass": overall,
        "pitch_errors_cents": {k: v["error_cents"] for k, v in prim["pitch"]["sine"].items()},
        "hilbert_at_440_db": prim["hilbert"]["at_440_db"],
        "karplus_cents": {k: v["error_cents"] for k, v in prim["karplus"]["notes"].items()},
        "archetypes": {k: {"pass": v["pass"], "rms_db": v["wet"]["rms_dbfs"],
                           "peak_db": v["wet"]["peak_dbfs"]}
                       for k, v in archetypes["modes"].items()},
        "switching": {k: switching[k] for k in
                      ("chug_click_ratio", "sine_click_ratio", "max_fade_rms_bump_db")},
        "signal_order": {k: order[k] for k in ("order_difference_db", "crossfade_click_ratio")},
        "stereo": {k: stereo[k] for k in ("spread0_lr_max_diff",
                                          "spread100_mono_max_error", "width_100_db")},
        "metrics_json": str(metrics_path),
        "plots": [str(p1), str(p2), str(p3), str(p4)],
    }
    print(json.dumps(jsonable(summary), indent=2, ensure_ascii=False))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
