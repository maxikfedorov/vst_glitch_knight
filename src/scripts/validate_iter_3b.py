#!/usr/bin/env python3
"""Iteration 3B acceptance suite: 9 gates, 53/53 dead controls, 6 reamp scenes.

Strictly numeric (numpy/scipy/soundfile/PIL). Writes JSON, dashboards and a
collage into docs/reports/iter_3B_plots/.
"""
from __future__ import annotations

import json
import subprocess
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
CLI = ROOT / "build_linux" / "gk_cli_artefacts" / "Release" / "gk_cli"
TESTS = ROOT / "data" / "test_inputs"
DATA = ROOT / "data" / "iter_3B"
TMP = ROOT / ".temp" / "iter_3B"
PLOTS = ROOT / "docs" / "reports" / "iter_3B_plots"
for p in (DATA, TMP, PLOTS):
    p.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reamp_proxy

EPS = 1e-12
DI = ["di_chug_dropE", "di_lead_plus24", "di_scrapes_dead", "di_clean_arpeggio"]
SYNTH = ["probe_delta", "probe_sine_110", "probe_sine_440", "probe_sine_7000",
         "probe_sweep_20_20k", "probe_stereo_decorrelated"]
MODES = ["SCREAM", "CYBER", "SHARD", "FORGE", "VEIL"]
SCREAM_NODES = { -12: 0.0, -1: 1.0 / 6.0, 0: 2.0 / 6.0, 1: 0.5,
                 6: 4.0 / 6.0, 11: 5.0 / 6.0, 12: 1.0 }
FORGE_NODES = {"E1": 0.0, "E2": 1.0 / 3.0, "E3": 2.0 / 3.0, "E4": 1.0}
FORGE_HZ = {"E1": 41.203, "E2": 82.407, "E3": 164.814, "E4": 329.628}


def db(x):
    return float(20.0 * np.log10(max(float(x), EPS)))


def rms_db(x):
    a = np.asarray(x, dtype=np.float64)
    return db(np.sqrt(np.mean(a ** 2) + EPS))


def read_wav(path):
    d, sr = sf.read(str(path), always_2d=True, dtype="float64")
    return d, int(sr)


def run_cli(name, inp, params=None, events=None, sweep=None, midi=None,
            bpm=120.0, block=512, sr=None, tail=0.0):
    out = TMP / f"{name}.wav"
    metrics = TMP / f"{name}.json"
    cmd = [str(CLI), "--in", str(inp), "--out", str(out),
           "--json-metrics", str(metrics), "--block-size", str(block),
           "--bpm", str(bpm), "--tail", str(tail)]
    if sr:
        cmd += ["--sr", str(sr)]
    for k, v in (params or {}).items():
        cmd += ["--param", f"{k}={v}"]
    for ev in (events or []):
        cmd += ["--event", f"{ev[0]}:{ev[1]}={ev[2]}"]
    if sweep:
        cmd += ["--sweep", sweep]
    for m in (midi or []):
        cmd += ["--midi-note" if m[0] == "n" else
                "--midi-cc" if m[0] == "c" else "--pitchbend", m[1]]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    except subprocess.TimeoutExpired:
        return {"name": name, "returncode": -9, "error": "timeout"}
    rec = {"name": name, "returncode": proc.returncode}
    if proc.returncode == 0 and metrics.exists():
        rec.update(json.loads(metrics.read_text()))
        rec["output_file"] = str(out)
    else:
        rec["error"] = proc.stderr.strip()[:400]
    return rec


def short_inputs():
    mapping = {"chug": "di_chug_dropE", "lead": "di_lead_plus24",
               "clean": "di_clean_arpeggio", "scrapes": "di_scrapes_dead"}
    paths = {}
    for key, stem in mapping.items():
        data, sr = read_wav(TESTS / f"{stem}.wav")
        n = min(data.shape[0], int(6.0 * sr))
        p = TMP / f"short_{key}.wav"
        sf.write(str(p), data[:n], sr, subtype="PCM_24")
        paths[key] = p
    return paths


def resampled_probe(sr):
    data, src = read_wav(TESTS / "probe_sine_440.wav")
    if src == sr:
        return TESTS / "probe_sine_440.wav"
    gcd = np.gcd(sr, src)
    y = signal.resample_poly(data[:, 0], sr // gcd, src // gcd)
    p = TMP / f"probe_440_{sr}.wav"
    sf.write(str(p), y, sr, subtype="PCM_24")
    return p


def spectral_peak(x, sr, fmin=20.0, fmax=None):
    x = np.asarray(x, dtype=np.float64)
    x = x[len(x) // 4:]
    x = x - x.mean()
    if fmax is None:
        fmax = sr * 0.45
    w = np.hanning(len(x))
    Y = np.abs(np.fft.rfft(x * w))
    f = np.fft.rfftfreq(len(x), 1.0 / sr)
    band = (f >= fmin) & (f <= fmax)
    Y[~band] = 0.0
    k = int(np.argmax(Y))
    if 0 < k < len(Y) - 1:
        a, b, c = (np.log(Y[k - 1] + EPS), np.log(Y[k] + EPS), np.log(Y[k + 1] + EPS))
        d = 0.5 * (a - c) / (a - 2.0 * b + c + EPS)
        return float((k + d) * sr / len(x))
    return float(f[k])


def cents(measured, target):
    return float(1200.0 * np.log2(max(measured, EPS) / max(target, EPS)))


def autocorr_period(x, sr, f_lo, f_hi):
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean()
    ac = np.correlate(x, x, mode="full")[len(x) - 1:]
    lo = max(1, int(sr / f_hi))
    hi = min(len(ac) - 2, int(sr / f_lo))
    k = lo + int(np.argmax(ac[lo:hi]))
    if 0 < k < len(ac) - 1:
        a, b, c = ac[k - 1], ac[k], ac[k + 1]
        d = 0.5 * (a - c) / (a - 2.0 * b + c + EPS)
        k = k + d
    return float(sr / k)


def fmt(v, n=2):
    return round(float(v), n)


# ---------------------------------------------------------------------------
# gate 1
# ---------------------------------------------------------------------------
def null_gate():
    res = []
    for stem in DI + SYNTH:
        r = run_cli(f"null_{stem}", TESTS / f"{stem}.wav", {"CORE_ENGAGE": 0})
        r["pass"] = (r.get("returncode") == 0 and r.get("max_abs_diff") == 0.0
                     and r.get("non_finite_samples") == 0)
        res.append(r)
    return res


# ---------------------------------------------------------------------------
# gate 2
# ---------------------------------------------------------------------------
def silence_gate():
    sweeps = [
        "CORE_WRATH=0:1", "CORE_DISCORD=0:1", "CORE_DECAY=0:1",
        "CORE_PURGE=0:1", "ADV_COMB_FEEDBACK=0:98.5",
        "ADV_BIT_DEPTH=4:16", "ADV_SR_REDUCE=1:64",
        "ADV_STEREO_SPREAD=0:100", "ADV_SIGNAL_ORDER=0:1",
    ]
    res = []
    for s in sweeps:
        r = run_cli("sil_" + s.split("=")[0], TESTS / "probe_silence_2s.wav",
                    {"CORE_ENGAGE": 1, "CORE_WRATH": 1, "CORE_ORDER": 4}, sweep=s)
        r["pass"] = (r.get("returncode") == 0
                     and r.get("output_peak_dbfs", 0.0) < -120.0
                     and r.get("non_finite_samples") == 0)
        res.append(r)
    # CORE_ORDER sweep separately (choice parameter).
    r = run_cli("sil_CORE_ORDER", TESTS / "probe_silence_2s.wav",
                {"CORE_ENGAGE": 1, "CORE_WRATH": 1}, sweep="CORE_ORDER=0:4")
    r["pass"] = (r.get("returncode") == 0 and r.get("output_peak_dbfs", 0.0) < -120.0
                 and r.get("non_finite_samples") == 0)
    res.append(r)
    # Event toggles on silence.
    r = run_cli("sil_events", TESTS / "probe_silence_2s.wav",
                {"CORE_ENGAGE": 0, "CORE_WRATH": 1},
                events=[(0.25, "CORE_ENGAGE", 1), (0.6, "CORE_SIEGE", 1),
                        (1.0, "ADV_SIGNAL_ORDER", 1), (1.4, "CORE_ORDER", 4),
                        (1.7, "CORE_ENGAGE", 0)])
    r["pass"] = (r.get("returncode") == 0 and r.get("output_peak_dbfs", 0.0) < -120.0
                 and r.get("non_finite_samples") == 0)
    res.append(r)
    return res


# ---------------------------------------------------------------------------
# gate 3
# ---------------------------------------------------------------------------
def primitives_gate(inputs):
    out = {}

    # --- pitch accuracy on a 440 Hz sine and lead DI ---
    pitch_rows = {}
    for st, node in SCREAM_NODES.items():
        if st not in (-12, -1, 1, 12):
            continue
        r = run_cli(f"pitch_{st}", TESTS / "probe_sine_440.wav",
                    {"CORE_ORDER": 0, "CORE_DISCORD": node, "CORE_WRATH": 1,
                     "CORE_PURGE": 0, "ADV_COMB_FEEDBACK": 0,
                     "ADV_PITCH_MIX": 100, "ADV_STEREO_SPREAD": 0})
        y, sr = read_wav(r["output_file"])
        mono = y.mean(axis=1)
        meas = spectral_peak(mono, sr, 50, 4000)
        tgt = 440.0 * 2.0 ** (st / 12.0)
        err = cents(meas, tgt)
        slope = float(np.max(np.abs(np.diff(mono))) /
                      (np.max(np.abs(np.diff(mono[: sr]))) + EPS))
        pitch_rows[str(st)] = {"target_hz": fmt(tgt), "measured_hz": fmt(meas),
                               "error_cents": fmt(err, 2),
                               "max_slope_ratio": fmt(slope, 3),
                               "pass": abs(err) < 50.0}
    # Lead DI ratio check.
    lead_row = {}
    dry, sr = read_wav(inputs["lead"])
    dry_peak = spectral_peak(dry.mean(axis=1), sr, 100, 5000)
    for st, node in (( -12, 0.0), (-1, 1.0 / 6.0), (1, 0.5), (12, 1.0)):
        r = run_cli(f"pitch_lead_{st}", inputs["lead"],
                    {"CORE_ORDER": 0, "CORE_DISCORD": node, "CORE_WRATH": 1,
                     "CORE_PURGE": 0, "ADV_COMB_FEEDBACK": 0,
                     "ADV_PITCH_MIX": 100, "ADV_STEREO_SPREAD": 0})
        y, _ = read_wav(r["output_file"])
        wet_peak = spectral_peak(y.mean(axis=1), sr, 100, 6000)
        ratio = wet_peak / max(dry_peak, EPS)
        exp = 2.0 ** (st / 12.0)
        lead_row[str(st)] = {"dry_hz": fmt(dry_peak), "wet_hz": fmt(wet_peak),
                             "ratio_error_pct": fmt(100.0 * (ratio / exp - 1.0), 2)}
    # Discord sweep clickless.
    sweep_r = run_cli("pitch_sweep", TESTS / "probe_sine_440.wav",
                      {"CORE_ORDER": 0, "CORE_WRATH": 1, "CORE_PURGE": 0,
                       "ADV_COMB_FEEDBACK": 0, "ADV_PITCH_MIX": 100},
                      sweep="CORE_DISCORD=0:1")
    sy, _ = read_wav(sweep_r["output_file"])
    sm = sy.mean(axis=1)
    win = max(1, int(0.01 * (sr)))
    frames = len(sm) // win
    env = np.sqrt(np.mean(sm[: frames * win].reshape(frames, win) ** 2, axis=1) + EPS)
    jump = float(np.max(np.abs(np.diff(20.0 * np.log10(env + EPS)))))
    # A pitch sweep legitimately changes level; a click would show as a
    # sample-slope spike, not as a 10 ms RMS change.
    ref_slope = float(np.max(np.abs(np.diff(
        0.5 * np.sin(2.0 * np.pi * 440.0 * np.arange(len(sm)) / sr)))))
    slope_ratio = float(np.max(np.abs(np.diff(sm))) / max(ref_slope, EPS))
    out["pitch"] = {
        "sine": pitch_rows, "lead": lead_row,
        "sweep": {"max_block_rms_jump_db": fmt(jump, 2),
                  "max_slope_ratio": fmt(slope_ratio, 3),
                  "non_finite": sweep_r.get("non_finite_samples"),
                  "pass": bool(slope_ratio < 3.0
                               and sweep_r.get("non_finite_samples") == 0)},
        "pass": bool(all(v["pass"] for v in pitch_rows.values())
                     and all(abs(v["ratio_error_pct"]) < 3.0 for v in lead_row.values())
                     and slope_ratio < 3.0),
    }

    # --- Hilbert image rejection ---
    r = run_cli("hilbert", TESTS / "probe_sine_440.wav",
                {"CORE_ORDER": 1, "CORE_DISCORD": 0.63, "CORE_WRATH": 1,
                 "CORE_DECAY": 0, "ADV_RING_FS_MORPH": 100,
                 "ADV_CRUSH_MIX": 0, "CORE_PURGE": 0, "ADV_STEREO_SPREAD": 0})
    y, sr = read_wav(r["output_file"])
    mono = y.mean(axis=1)
    n = len(mono)
    Y = np.abs(np.fft.rfft(mono * np.hanning(n)))
    f = np.fft.rfftfreq(n, 1.0 / sr)
    band = (f > 500) & (f < 900)
    wanted = float(f[band][np.argmax(Y[band])])
    image = abs(440.0 - (wanted - 440.0))
    def mag(fr):
        return float(Y[int(np.argmin(np.abs(f - fr)))])
    supp = 20.0 * np.log10((mag(wanted) + EPS) / (mag(image) + EPS))
    out["hilbert"] = {"wanted_hz": fmt(wanted, 1), "image_hz": fmt(image, 1),
                      "suppression_db": fmt(supp, 1), "pass": bool(supp >= 30.0)}

    # --- Karplus tuning on an impulse ---
    kp = {}
    for name, node in FORGE_NODES.items():
        r = run_cli(f"kp_{name}", TESTS / "probe_delta.wav",
                    {"CORE_ORDER": 3, "CORE_DISCORD": node, "CORE_WRATH": 1,
                     "CORE_DECAY": 0.4, "CORE_PURGE": 0, "ADV_PICK_BLEND": 0,
                     "ADV_STEREO_SPREAD": 0}, tail=4.0)
        y, sr = read_wav(r["output_file"])
        mono = y.mean(axis=1)
        # probe_delta has the impulse at 0.5 s; analyse the ringdown after it.
        seg = mono[int(0.56 * sr):int(2.0 * sr)]
        meas = autocorr_period(seg, sr, FORGE_HZ[name] * 0.75,
                               FORGE_HZ[name] * 1.25)
        err = cents(meas, FORGE_HZ[name])
        kp[name] = {"target_hz": FORGE_HZ[name], "measured_hz": fmt(meas, 3),
                    "error_cents": fmt(err, 2), "pass": abs(err) < 10.0}
    # FORGE on scrapes: MIDI note E2 vs DISCORD E3.
    r_midi = run_cli("forge_midi", inputs["scrapes"],
                     {"CORE_ORDER": 3, "CORE_WRATH": 0.9, "CORE_PURGE": 0,
                      "ADV_MIDI_PITCH_FOLLOW": 1, "ADV_STEREO_SPREAD": 0},
                     midi=[("n", "0.2:40:100:2.0")])
    r_disc = run_cli("forge_disc", inputs["scrapes"],
                     {"CORE_ORDER": 3, "CORE_DISCORD": 2.0 / 3.0,
                      "CORE_WRATH": 0.9, "CORE_PURGE": 0, "ADV_STEREO_SPREAD": 0})
    def prominence(path, f_target):
        y, sr = read_wav(path)
        mono = y.mean(axis=1)
        Y = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
        fr = np.fft.rfftfreq(len(mono), 1.0 / sr)
        near = np.abs(fr - f_target) < f_target * 0.05
        band = (fr > f_target * 0.55) & (fr < f_target * 1.8)
        return 20.0 * np.log10((np.max(Y[near]) + EPS) / (np.median(Y[band]) + EPS))
    p_midi = prominence(r_midi["output_file"], FORGE_HZ["E2"])
    p_disc = prominence(r_disc["output_file"], FORGE_HZ["E3"])
    out["karplus"] = {"notes": kp,
                      "scrapes": {"midi_note": r_midi.get("midi_note"),
                                  "midi_have_note": r_midi.get("midi_have_note"),
                                  "e2_prominence_db": fmt(p_midi, 1),
                                  "discord_e3_prominence_db": fmt(p_disc, 1)},
                      "pass": bool(all(v["pass"] for v in kp.values())
                                   and p_midi > 3.0 and p_disc > 3.0)}

    # --- VEIL dropout duty telemetry ---
    veil = {}
    for dec in (0.0, 0.5, 1.0):
        r = run_cli(f"veil_duty_{dec}", TESTS / "probe_sine_440.wav",
                    {"CORE_ORDER": 4, "CORE_DECAY": dec, "CORE_WRATH": 1,
                     "CORE_PURGE": 0, "ADV_STEREO_SPREAD": 0})
        frac = float(r.get("veil_dropout_frac", 0.0))
        veil[str(dec)] = {"dropout_frac": fmt(frac, 4),
                          "non_finite": r.get("non_finite_samples"),
                          "peak_dbfs": fmt(r.get("output_peak_dbfs", 0.0), 2)}
    duty_pass = (veil["0.0"]["dropout_frac"] < 0.005
                 and 0.02 <= veil["0.5"]["dropout_frac"] <= 0.04
                 and 0.10 <= veil["1.0"]["dropout_frac"] <= 0.15)
    out["veil"] = {"duty": veil, "pass": bool(duty_pass)}
    out["pass"] = bool(out["pitch"]["pass"] and out["hilbert"]["pass"]
                       and out["karplus"]["pass"] and out["veil"]["pass"])
    return out


# ---------------------------------------------------------------------------
# gate 4
# ---------------------------------------------------------------------------
def switching_gate(inputs):
    base = {"CORE_WRATH": 0.5, "CORE_PURGE": 0.3, "CORE_ENGAGE": 1,
            "ADV_STEREO_SPREAD": 0}
    # Balance is measured on each archetype's reference DI (same as the 3A
    # calibration): lead for SCREAM, chug for CYBER/SHARD, scrapes for FORGE,
    # clean for VEIL.
    ref_di = {0: inputs["lead"], 1: inputs["chug"], 2: inputs["chug"],
              3: inputs["scrapes"], 4: inputs["clean"]}
    mode_rms = {}
    mode_outputs = {}
    for mode in range(5):
        r = run_cli(f"balance_{mode}", ref_di[mode], dict(base, CORE_ORDER=mode))
        mode_rms[MODES[mode]] = r.get("output_rms_dbfs", -200.0)
        # Click reference uses the same signal as the switch test (chug).
        rc = run_cli(f"balance_chug_{mode}", inputs["chug"],
                     dict(base, CORE_ORDER=mode))
        mode_outputs[mode] = rc.get("output_file")
    spread = max(mode_rms.values()) - min(mode_rms.values())
    mean_rms = float(np.mean(list(mode_rms.values())))
    max_dev = max(abs(v - mean_rms) for v in mode_rms.values())

    # Mode switch sequence on chug and sine.
    switch_results = {}
    for key, inp in (("chug", inputs["chug"]), ("sine", TESTS / "probe_sine_440.wav")):
        r = run_cli(f"switch_{key}", inp, dict(base),
                    events=[(2.0, "CORE_ORDER", 1), (4.0, "CORE_ORDER", 3),
                            (6.0, "CORE_ORDER", 4)])
        y, sr = read_wav(r["output_file"])
        mono = y.mean(axis=1)
        # Reference slope = max slope of the individual mode outputs.
        ref = 0.0
        for p in mode_outputs.values():
            yy, _ = read_wav(p)
            ref = max(ref, float(np.max(np.abs(np.diff(yy.mean(axis=1))))))
        click = float(np.max(np.abs(np.diff(mono)))) / max(ref, EPS)
        # RMS bump around each switch (18..38 ms after the event).
        bumps = []
        for t_sw, m_next in ((2.0, 1), (4.0, 3), (6.0, 4)):
            a = int((t_sw + 0.018) * sr)
            b = min(len(mono), int((t_sw + 0.038) * sr))
            if b > a:
                seg = rms_db(mono[a:b])
                ref_db = max(mode_rms[MODES[m_next]],
                             mode_rms[MODES[0]])
                bumps.append(seg - ref_db)
        switch_results[key] = {
            "click_ratio": fmt(click, 3),
            "max_fade_bump_db": fmt(max(bumps) if bumps else 0.0, 2),
            "non_finite": r.get("non_finite_samples"),
            "pass": bool(click < 2.0 and (not bumps or max(bumps) < 3.0)
                         and r.get("non_finite_samples") == 0),
        }

    # Signal order: a dramatic tape-stop SIEGE makes the two orders
    # non-commutative. The difference is reported relative to the dry signal.
    order_base = dict(base, CORE_ORDER=0, CORE_WRATH=1.0, CORE_DECAY=1.0,
                      ADV_DRIFT_SHAPE=0, ADV_THRU_DUCK=0,
                      ADV_COMB_FEEDBACK=85)
    order_runs = {}
    for order in (0, 1):
        r = run_cli(f"order_{order}", inputs["chug"],
                    dict(order_base, ADV_SIGNAL_ORDER=order),
                    events=[(0.3, "CORE_SIEGE", 1)])
        order_runs[order] = r
    oy0, sr = read_wav(order_runs[0]["output_file"])
    oy1, _ = read_wav(order_runs[1]["output_file"])
    dry, _ = read_wav(inputs["chug"])
    diff_db = rms_db(oy0 - oy1) - rms_db(dry)
    # Crossfade the order while running.
    r_os = run_cli("order_switch", inputs["chug"], dict(order_base),
                   events=[(0.3, "CORE_SIEGE", 1), (1.5, "ADV_SIGNAL_ORDER", 1)])
    oy, _ = read_wav(r_os["output_file"])
    ref = max(float(np.max(np.abs(np.diff(oy0.mean(axis=1))))),
              float(np.max(np.abs(np.diff(oy1.mean(axis=1))))))
    oc = float(np.max(np.abs(np.diff(oy.mean(axis=1))))) / max(ref, EPS)
    order = {"difference_db": fmt(diff_db, 2), "crossfade_click_ratio": fmt(oc, 3),
             "non_finite": r_os.get("non_finite_samples"),
             "pass": bool(diff_db > -20.0 and oc < 2.0
                          and r_os.get("non_finite_samples") == 0)}

    return {"balance": {k: fmt(v, 2) for k, v in mode_rms.items()},
            "balance_spread_db": fmt(spread, 2),
            "balance_max_dev_db": fmt(max_dev, 2),
            "balance_pass": bool(max_dev < 2.5),
            "switching": switch_results,
            "signal_order": order,
            "pass": bool(max_dev < 2.5
                         and all(v["pass"] for v in switch_results.values())
                         and order["pass"])}


# ---------------------------------------------------------------------------
# gate 5
# ---------------------------------------------------------------------------
def stereo_gate(inputs):
    # SYS_MIX=100 isolates the wet branch: the dry stereo path is irrelevant
    # when verifying the L==R invariant of the spreader itself.
    base = {"CORE_ORDER": 0, "CORE_WRATH": 0.5, "CORE_PURGE": 0.3,
            "SYS_MIX": 100}
    r0 = run_cli("stereo0", inputs["lead"], dict(base, ADV_STEREO_SPREAD=0))
    r100 = run_cli("stereo100", inputs["lead"], dict(base, ADV_STEREO_SPREAD=100))
    y0, sr = read_wav(r0["output_file"])
    y100, _ = read_wav(r100["output_file"])
    # Skip the 8 ms ENGAGE fade: the dry stereo path is blended during it.
    s0 = int(0.1 * sr)
    y0 = y0[s0:]
    y100 = y100[s0:]
    lr0 = float(np.max(np.abs(y0[:, 0] - y0[:, 1])))
    mono0 = y0.mean(axis=1)
    mono100 = y100.mean(axis=1)
    # PCM_24 quantisation is ~6e-8; the M/S identity is exact in float.
    err = float(np.max(np.abs(mono100 - mono0)))
    width = rms_db(y100[:, 0] - y100[:, 1]) - rms_db(mono100)
    return {"spread0_lr_max_diff": lr0, "mono_max_error": err,
            "width_db": fmt(width, 2),
            "non_finite": r100.get("non_finite_samples"),
            "pass": bool(lr0 == 0.0 and err < 1e-5 and width > 0.0
                         and r100.get("non_finite_samples") == 0)}


# ---------------------------------------------------------------------------
# gate 6
# ---------------------------------------------------------------------------
def feedback_gate(inputs):
    res = {}
    for mode in range(5):
        r = run_cli(f"torture_{mode}", inputs["chug"],
                    {"CORE_ORDER": mode, "CORE_WRATH": 1.0,
                     "CORE_DECAY": 1.0, "ADV_COMB_FEEDBACK": 98.5,
                     "ADV_TEMPORAL_FB": 96, "ADV_PRE_SAT_DRIVE": 100,
                     "ADV_INPUT_TRIM": 12, "SYS_OUTPUT": 12,
                     "CORE_SIEGE": 1, "ADV_DRIFT_SHAPE": 2},
                    events=[(0.5, "CORE_SIEGE", 1), (4.0, "CORE_SIEGE", 0)],
                    tail=6.0)
        y, sr = read_wav(r["output_file"])
        mono = y.mean(axis=1)
        tail = mono[-int(0.5 * sr):]
        res[MODES[mode]] = {
            "peak_dbfs": fmt(r.get("output_peak_dbfs", 0.0), 2),
            "non_finite": r.get("non_finite_samples"),
            "tail_rms_db": fmt(rms_db(tail), 2),
            "pass": bool(r.get("non_finite_samples") == 0
                         and r.get("output_peak_dbfs", 0.0) <= -0.09
                         and rms_db(tail) < -50.0),
        }
    return {"modes": res, "pass": bool(all(v["pass"] for v in res.values()))}


# ---------------------------------------------------------------------------
# gate 7 — 53/53 dead controls
# ---------------------------------------------------------------------------
def dead_control_gate(inputs):
    c = {"CORE_ENGAGE": 1, "CORE_WRATH": 0.5, "CORE_PURGE": 0.3}
    siege = dict(c, CORE_DECAY=0.7, ADV_DRIFT_SHAPE=0)
    sev = [(0.3, "CORE_SIEGE", 1)]
    tests = [
        # CORE
        ("CORE_WRATH", 0.0, 1.0, "chug", dict(c, CORE_ORDER=0), [], []),
        ("CORE_DISCORD", 0.0, 1.0, "chug", dict(c, CORE_ORDER=1), [], []),
        ("CORE_CLEAVE", 20, 200, "chug", siege, sev, []),
        ("CORE_DECAY", 0.0, 1.0, "chug", siege, sev, []),
        ("CORE_PURGE", 0.0, 1.0, "chug", c, [], []),
        ("CORE_INSTINCT", 0, 2, "chug", dict(c, CORE_ORDER=0, CORE_WRATH=0.8), [], []),
        ("CORE_ORDER", 0, 4, "chug", c, [], []),
        ("CORE_ENGAGE", 0, 1, "chug", {}, [], []),
        ("CORE_SIEGE", 0, 1, "chug", c, [], []),
        # SYS
        ("SYS_MIX", 0, 100, "chug", c, [], []),
        ("SYS_OUTPUT", -18, 12, "chug", c, [], []),
        ("SYS_MIDI_CHANNEL", 2, 3, "scrapes",
         dict(c, CORE_ORDER=3, CORE_WRATH=0.9, ADV_MIDI_PITCH_FOLLOW=1),
         [], [("n", "0.2:40:100:1.5:2")]),
        # ADV I
        ("ADV_INPUT_TRIM", -12, 12, "chug", c, [], []),
        ("ADV_GATE_ENABLE", 0, 1, "scrapes", dict(c, ADV_GATE_THRESHOLD=-30), [], []),
        ("ADV_GATE_THRESHOLD", -80, -20, "scrapes",
         dict(c, ADV_GATE_ENABLE=1), [], []),
        ("ADV_GATE_RELEASE", 5, 500, "scrapes",
         dict(c, ADV_GATE_ENABLE=1, ADV_GATE_THRESHOLD=-30), [], []),
        ("ADV_BRAIN_SENS", 0, 100, "chug", dict(c, CORE_INSTINCT=1), [], []),
        ("ADV_BRAIN_ATTACK", 1, 50, "chug", dict(c, CORE_INSTINCT=1), [], []),
        ("ADV_BRAIN_RELEASE", 20, 500, "chug", dict(c, CORE_INSTINCT=1), [], []),
        ("ADV_BRAIN_BPF_LO", 80, 400, "chug", dict(c, CORE_INSTINCT=1), [], []),
        ("ADV_BRAIN_BPF_HI", 2000, 8000, "chug", dict(c, CORE_INSTINCT=1), [], []),
        ("ADV_BRAIN_MIDI", 0, 1, "chug",
         dict(c, CORE_INSTINCT=2, CORE_WRATH=0.8), [], [("n", "0.2:40:100:1.0")]),
        # ADV II
        ("ADV_SIEGE_LATCH", 0, 1, "chug", c,
         [(0.4, "CORE_SIEGE", 1), (0.9, "CORE_SIEGE", 0)], []),
        ("ADV_BPM_SYNC", 0, 1, "chug", dict(siege, ADV_BPM_SYNC=0), sev, []),
        ("ADV_CLEAVE_DIV", 0, 6, "chug", dict(siege, ADV_BPM_SYNC=1), sev, []),
        ("ADV_XFADE_MS", 1, 8, "chug", siege, sev, []),
        ("ADV_ZC_SNAP", 0, 1, "chug", siege, sev, []),
        ("ADV_DRIFT_SHAPE", 0, 3, "chug", siege, sev, []),
        ("ADV_THRU_DUCK", 0, 100, "chug", siege, sev, []),
        ("ADV_TEMPORAL_FB", 0, 96, "chug", siege, sev, []),
        ("ADV_DRIFT_CENTS", -50, 50, "chug", siege, sev, []),
        # ADV III
        ("ADV_PITCH_MIX", 0, 100, "lead", dict(c, CORE_ORDER=0), [], []),
        ("ADV_PITCH_SMOOTH", 0, 1, "lead", dict(c, CORE_ORDER=0),
         [(1.0, "CORE_DISCORD", 1.0)], []),
        ("ADV_PITCH_MICRO", -50, 50, "lead", dict(c, CORE_ORDER=0), [], []),
        ("ADV_COMB_DELAY", 1.5, 25, "lead", dict(c, CORE_ORDER=0), [], []),
        ("ADV_COMB_FEEDBACK", 0, 98.5, "lead", dict(c, CORE_ORDER=0), [], []),
        ("ADV_RING_FS_MORPH", 0, 100, "chug", dict(c, CORE_ORDER=1), [], []),
        ("ADV_BIT_DEPTH", 4, 16, "chug",
         dict(c, CORE_ORDER=1, ADV_CRUSH_MIX=100), [], []),
        ("ADV_SR_REDUCE", 1, 64, "chug",
         dict(c, CORE_ORDER=1, ADV_CRUSH_MIX=100), [], []),
        # A 16-bit/1x crusher is intentionally transparent; test the mix with
        # a deliberately crushed base so the control is in a relevant context.
        ("ADV_CRUSH_MIX", 0, 100, "chug",
         dict(c, CORE_ORDER=1, ADV_BIT_DEPTH=4, ADV_SR_REDUCE=16), [], []),
        ("ADV_MIDI_PITCH_FOLLOW", 0, 1, "scrapes",
         dict(c, CORE_ORDER=3, CORE_WRATH=0.9), [], [("n", "0.2:40:100:1.5")]),
        # ADV IV
        ("ADV_HPF_MANUAL", 20, 400, "chug", dict(c, ADV_PURGE_LINK=0), [], []),
        ("ADV_LPF_MANUAL", 3000, 20000, "chug", dict(c, ADV_PURGE_LINK=0), [], []),
        ("ADV_MID_FREQ", 800, 5000, "chug",
         dict(c, ADV_PURGE_LINK=0, ADV_MID_GAIN=6), [], []),
        ("ADV_MID_GAIN", 0, 6, "chug", dict(c, ADV_PURGE_LINK=0), [], []),
        ("ADV_PICK_BLEND", 0, 100, "chug",
         dict(c, CORE_PURGE=0.5, ADV_PRE_SAT_DRIVE=20), [], []),
        ("ADV_PRE_SAT_DRIVE", 0, 100, "chug", c, [], []),
        ("ADV_PURGE_LINK", 0, 1, "chug", dict(c, CORE_PURGE=0.7), [], []),
        # ADV V
        ("ADV_SIGNAL_ORDER", 0, 1, "chug",
         dict(c, CORE_ORDER=0, CORE_WRATH=1.0, CORE_DECAY=1.0,
              ADV_DRIFT_SHAPE=0, ADV_THRU_DUCK=0,
              ADV_COMB_FEEDBACK=85), sev, []),
        ("ADV_STEREO_SPREAD", 0, 100, "lead", dict(c, CORE_ORDER=0), [], []),
        ("ADV_MIDI_NOTE_MIN", 24, 41, "scrapes",
         dict(c, CORE_ORDER=3, CORE_WRATH=0.9, ADV_MIDI_PITCH_FOLLOW=1),
         [], [("n", "0.2:40:100:1.5")]),
        ("ADV_MIDI_NOTE_MAX", 96, 39, "scrapes",
         dict(c, CORE_ORDER=3, CORE_WRATH=0.9, ADV_MIDI_PITCH_FOLLOW=1),
         [], [("n", "0.2:40:100:1.5")]),
        ("ADV_PITCHBEND_RANGE", 1, 24, "scrapes",
         dict(c, CORE_ORDER=3, CORE_WRATH=0.9, ADV_MIDI_PITCH_FOLLOW=1),
         [], [("n", "0.2:40:100:2.0"), ("b", "0.4:16383:1")]),
    ]
    res = {}
    for pid, a, b, inp, base, ev, midi in tests:
        ra = run_cli(f"dead_{pid}_a", inputs[inp], {**base, pid: a}, ev, midi=midi)
        rb = run_cli(f"dead_{pid}_b", inputs[inp], {**base, pid: b}, ev, midi=midi)
        if ra.get("returncode") != 0 or rb.get("returncode") != 0:
            res[pid] = {"delta_rms_db": None, "pass": False,
                        "error": (ra.get("error") or rb.get("error"))}
            continue
        ya, _ = read_wav(ra["output_file"])
        yb, _ = read_wav(rb["output_file"])
        n = min(len(ya), len(yb))
        delta = rms_db(ya[:n] - yb[:n])
        res[pid] = {"delta_rms_db": fmt(delta, 3),
                    "pass": bool(delta > -100.0)}
    passed = sum(1 for v in res.values() if v["pass"])
    return {"tests": res, "passed": passed, "total": len(res),
            "pass": bool(len(res) == 53 and passed == 53)}


# ---------------------------------------------------------------------------
# gate 8
# ---------------------------------------------------------------------------
def multi_sr_gate(inputs):
    rows = []
    for sr in (44100, 48000, 96000):
        inp = resampled_probe(sr)
        for block in (16, 64, 512, 2048):
            for mode in range(5):
                r = run_cli(f"msr_{sr}_{block}_{mode}", inp,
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
    # Steady-state vs transition RTF at 96 kHz.
    steady = run_cli("rtf_steady", TESTS / "probe_sine_440.wav",
                     {"CORE_ORDER": 0, "CORE_WRATH": 0.8}, sr=96000, block=64)
    trans = run_cli("rtf_transition", TESTS / "probe_sine_440.wav",
                    {"CORE_ORDER": 0, "CORE_WRATH": 0.8},
                    events=[(0.3, "CORE_ORDER", 1), (0.5, "CORE_ORDER", 3),
                            (0.7, "CORE_ORDER", 4), (0.9, "ADV_SIGNAL_ORDER", 1)],
                    sr=96000, block=64)
    rtfs = [r["rtf"] for r in rows if r["rtf"] is not None]
    max_rtf = max(rtfs) if rtfs else 999.0
    return {"rows": rows, "max_rtf": fmt(max_rtf, 5),
            "steady_rtf_96k": fmt(steady.get("rtf", 999.0), 5),
            "transition_rtf_96k": fmt(trans.get("rtf", 999.0), 5),
            "pass": bool(max_rtf < 0.025 and all(r["pass"] for r in rows))}


# ---------------------------------------------------------------------------
# gate 9 — six benchmark scenarios + reamp
# ---------------------------------------------------------------------------
def reamp_gate(inputs):
    scenes = [
        ("01_northlane_scream_plus24", inputs["lead"],
         dict(CORE_ORDER=0, CORE_DISCORD=1.0 / 6.0, CORE_WRATH=0.6,
              CORE_PURGE=0.7), [], []),
        ("02_mirar_cyber_chug", inputs["chug"],
         dict(CORE_ORDER=1, CORE_WRATH=0.55, CORE_DECAY=0.4,
              CORE_PURGE=0.8, ADV_CRUSH_MIX=70), [], []),
        ("03_raptio_kinetic_breakdown", inputs["chug"],
         dict(CORE_ORDER=2, CORE_WRATH=0.7, CORE_DECAY=0.65,
              CORE_PURGE=0.5, ADV_DRIFT_SHAPE=0, ADV_COMB_FEEDBACK=60),
         [(1.5, "CORE_SIEGE", 1), (4.5, "CORE_SIEGE", 0)], []),
        ("04_imd_choking_drone", inputs["chug"],
         dict(CORE_ORDER=0, CORE_WRATH=0.8, CORE_CLEAVE=10,
              CORE_PURGE=0.75, ADV_THRU_DUCK=70, ADV_COMB_FEEDBACK=70),
         [(1.0, "CORE_SIEGE", 1), (4.0, "CORE_SIEGE", 0)], []),
        ("05_forge_tuned_scrapes_midi", inputs["scrapes"],
         dict(CORE_ORDER=3, CORE_WRATH=0.9, CORE_PURGE=0.2,
              ADV_MIDI_PITCH_FOLLOW=1), [],
         [("n", "0.2:40:100:1.0"), ("n", "1.3:43:100:1.0"),
          ("n", "2.4:47:100:1.0")]),
        ("06_veil_corrupted_clean", inputs["clean"],
         dict(CORE_ORDER=4, CORE_WRATH=0.7, CORE_DECAY=0.6,
              CORE_PURGE=0.1, SYS_MIX=45, ADV_STEREO_SPREAD=50), [], []),
    ]
    res = {}
    for name, inp, params, ev, midi in scenes:
        r = run_cli(name, inp, params, ev, midi=midi)
        wet_path = DATA / f"wet_{name}.wav"
        out = Path(r["output_file"])
        data, sr = read_wav(out)
        sf.write(str(wet_path), data, sr, subtype="PCM_24")
        reamp_path = DATA / f"reamped_{name}.wav"
        reamp = reamp_proxy.reamp_file(wet_path, reamp_path)
        res[name] = {
            "wet": {"peak_dbfs": fmt(r.get("output_peak_dbfs", 0.0), 2),
                    "rms_dbfs": fmt(r.get("output_rms_dbfs", 0.0), 2),
                    "non_finite": r.get("non_finite_samples"),
                    "active_mode": r.get("active_mode"),
                    "midi_note": r.get("midi_note")},
            "reamped": reamp["reamped_metrics"],
            "pass": bool(r.get("returncode") == 0
                         and r.get("non_finite_samples") == 0
                         and r.get("output_peak_dbfs", 0.0) <= 0.0),
        }
    return {"scenes": res, "pass": bool(all(v["pass"] for v in res.values()))}


# ---------------------------------------------------------------------------
# plots
# ---------------------------------------------------------------------------
def style(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=10, fontweight="bold")
    ax.set_xlabel(xlabel, fontsize=8)
    ax.set_ylabel(ylabel, fontsize=8)
    ax.grid(True, alpha=0.25)
    ax.tick_params(labelsize=7)


def plot_primitives(P):
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    ax = axes[0, 0]
    keys = list(P["pitch"]["sine"].keys())
    ax.bar(keys, [P["pitch"]["sine"][k]["error_cents"] for k in keys], color="#b5651d")
    ax.axhline(50, color="r", ls="--", lw=0.8); ax.axhline(-50, color="r", ls="--", lw=0.8)
    ax.axhline(0, color="k", lw=0.8)
    style(ax, "C++ pitch accuracy (440 Hz)", "interval, st", "cents")

    ax = axes[0, 1]
    ax.bar(["440 Hz"], [P["hilbert"]["suppression_db"]], color="#2f6f9f")
    ax.axhline(30, color="r", ls="--", lw=0.8)
    style(ax, "C++ IIR Hilbert image rejection", "", "dB")

    ax = axes[1, 0]
    names = list(P["karplus"]["notes"].keys())
    ax.bar(names, [P["karplus"]["notes"][n]["error_cents"] for n in names], color="#4c7a34")
    ax.axhline(10, color="r", ls="--", lw=0.8); ax.axhline(-10, color="r", ls="--", lw=0.8)
    style(ax, "C++ Karplus tuning (impulse)", "note", "cents")

    ax = axes[1, 1]
    d = P["veil"]["duty"]
    labels = list(d.keys())
    ax.bar(labels, [d[k]["dropout_frac"] * 100 for k in labels], color="#6a4c93")
    style(ax, "VEIL dropout duty telemetry", "CORE_DECAY", "% samples")
    fig.suptitle("Glitch Knight 3B - Stage 2 C++ primitives", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    p = PLOTS / "primitives_3b.png"; fig.savefig(p, dpi=130); plt.close(fig)
    return p


def plot_switching(S):
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    ax = axes[0, 0]
    keys = list(S["switching"].keys())
    ax.bar(keys, [S["switching"][k]["click_ratio"] for k in keys], color="#2f6f9f")
    ax.axhline(2.0, color="r", ls="--", lw=0.8)
    style(ax, "Clickless CORE_ORDER switching", "signal", "peak-slope ratio")

    ax = axes[0, 1]
    names = list(S["balance"].keys())
    ax.bar(names, [S["balance"][n] for n in names], color="#b5651d")
    style(ax, "Per-mode static trim @ WRATH 50%", "mode", "RMS, dBFS")

    ax = axes[1, 0]
    keys = list(S["switching"].keys())
    ax.bar(keys, [S["switching"][k]["max_fade_bump_db"] for k in keys], color="#4c7a34")
    ax.axhline(3.0, color="r", ls="--", lw=0.8)
    style(ax, "RMS bump in the 20 ms fade", "signal", "dB")

    ax = axes[1, 1]
    o = S["signal_order"]
    ax.bar(["difference", "click ratio"], [o["difference_db"], o["crossfade_click_ratio"]],
           color=["#6a4c93", "#2f6f9f"])
    style(ax, "ADV_SIGNAL_ORDER (SIEGE active)", "", "dB / ratio")
    fig.suptitle("Glitch Knight 3B - switching, balance and signal order",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    p = PLOTS / "switching_3b.png"; fig.savefig(p, dpi=130); plt.close(fig)
    return p


def plot_dead(D):
    items = sorted(((k, v.get("delta_rms_db", -200.0)) for k, v in D["tests"].items()),
                   key=lambda x: x[1])
    fig, ax = plt.subplots(figsize=(13, 7))
    names = [k for k, _ in items]
    vals = [max(-120.0, v) for _, v in items]
    ax.barh(names, vals, color="#3b5ea3")
    ax.axvline(-100, color="r", ls="--", lw=0.8)
    ax.set_xlim(-125, 0)
    style(ax, f"Dead-Control Audit: {D['passed']}/{D['total']} PASS",
          "delta RMS, dB", "parameter")
    fig.tight_layout()
    p = PLOTS / "dead_control_3b.png"; fig.savefig(p, dpi=130); plt.close(fig)
    return p


def plot_reamp(R):
    names = list(R["scenes"].keys())
    fig, axes = plt.subplots(len(names), 2, figsize=(13, 15))
    for row, name in enumerate(names):
        for col, path in enumerate((DATA / f"wet_{name}.wav",
                                    DATA / f"reamped_{name}.wav")):
            y, sr = read_wav(path)
            mono = y.mean(axis=1)
            f, t, S = signal.spectrogram(mono, fs=sr, nperseg=1024, noverlap=768)
            ax = axes[row, col]
            ax.pcolormesh(t, f, 10 * np.log10(S + EPS), shading="auto",
                          cmap="magma", vmin=-120, vmax=-20)
            ax.set_yscale("log"); ax.set_ylim(45, min(12000, sr / 2))
            ax.set_title(("wet " if col == 0 else "reamped ") + name, fontsize=7)
            ax.tick_params(labelsize=6)
        m = R["scenes"][name]["reamped"]
        axes[row, 1].text(0.02, 0.98,
                          f"peak {m['peak_dbfs']:.1f}  crest {m['crest_factor_db']:.1f}\n"
                          f"sub<120 {m['sub_mud_lt120_ratio']*100:.1f}%  "
                          f"alias>8k {m['alias_gt8k_ratio']:.1e}",
                          transform=axes[row, 1].transAxes, va="top", ha="left",
                          fontsize=6, color="white",
                          bbox=dict(facecolor="black", alpha=0.55, pad=2))
    fig.suptitle("Glitch Knight 3B - six benchmark scenarios + amp proxy",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    p = PLOTS / "aip_6_scenarios.png"; fig.savefig(p, dpi=130); plt.close(fig)
    return p


def collage(paths, gates):
    width = 1500
    imgs = []
    for p in paths:
        im = Image.open(p).convert("RGB")
        h = int(im.height * width / im.width)
        imgs.append(im.resize((width, h), Image.LANCZOS))
    header = 120
    total_h = header + sum(im.height for im in imgs) + 20 * len(imgs)
    canvas = Image.new("RGB", (width, total_h), (24, 20, 18))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    ok = all(gates.values())
    draw.text((30, 22), f"GLITCH KNIGHT 3B  -  STAGE 2 C++  -  {'PASS' if ok else 'FAIL'}",
              fill=(120, 200, 120) if ok else (220, 90, 80), font=font)
    draw.text((30, 48), "  ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in gates.items()),
              fill=(210, 200, 185), font=font)
    y = header
    for im in imgs:
        canvas.paste(im, (0, y)); y += im.height + 20
    out = PLOTS / "visual_summary_collage.png"
    canvas.save(out)
    return out


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    print("[0/9] preparing short inputs")
    inputs = short_inputs()

    print("[1/9] null")
    null = null_gate()
    print("[2/9] silence / zero-point")
    silence = silence_gate()
    print("[3/9] primitives")
    prim = primitives_gate(inputs)
    print("[4/9] switching / balance / signal order")
    switch = switching_gate(inputs)
    print("[5/9] stereo")
    stereo = stereo_gate(inputs)
    print("[6/9] feedback torture")
    fb = feedback_gate(inputs)
    print("[7/9] dead control 53/53")
    dead = dead_control_gate(inputs)
    print("[8/9] multi-SR / multi-block / CPU")
    msr = multi_sr_gate(inputs)
    print("[9/9] six benchmark scenarios + reamp")
    reamp = reamp_gate(inputs)

    gates = {
        "null": all(r["pass"] for r in null),
        "silence": all(r["pass"] for r in silence),
        "primitives": prim["pass"],
        "switching": switch["pass"],
        "stereo": stereo["pass"],
        "feedback": fb["pass"],
        "dead_control": dead["pass"],
        "multi_sr": msr["pass"],
        "reamp": reamp["pass"],
    }
    overall = all(gates.values())
    M = {
        "iteration": "3B",
        "gates": gates,
        "overall_pass": bool(overall),
        "null": null,
        "silence": silence,
        "primitives": prim,
        "switching": switch,
        "stereo": stereo,
        "feedback": fb,
        "dead_control": dead,
        "multi_sr": msr,
        "reamp": reamp,
    }
    jpath = PLOTS / "validation_iter_3b.json"
    jpath.write_text(json.dumps(M, indent=2, ensure_ascii=False, default=float))

    print("[plots]")
    p1 = plot_primitives(prim)
    p2 = plot_switching(switch)
    p3 = plot_dead(dead)
    p4 = plot_reamp(reamp)
    p5 = collage([p1, p2, p3, p4], gates)

    summary = {
        "gates": gates, "overall_pass": overall,
        "max_rtf": msr["max_rtf"],
        "steady_rtf_96k": msr["steady_rtf_96k"],
        "transition_rtf_96k": msr["transition_rtf_96k"],
        "dead_control": f"{dead['passed']}/{dead['total']}",
        "balance_spread_db": switch["balance_spread_db"],
        "stereo_lr0": stereo["spread0_lr_max_diff"],
        "stereo_mono_err": stereo["mono_max_error"],
        "json": str(jpath), "plots": [str(p1), str(p2), str(p3), str(p4), str(p5)],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
