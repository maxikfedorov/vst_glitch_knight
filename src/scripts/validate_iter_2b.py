#!/usr/bin/env python3
"""Iteration 2B acceptance suite: 9 gates + Amp-in-the-Loop renders.

Strictly numeric (numpy/scipy/soundfile/PIL). Writes JSON, plots and a collage
into docs/reports/iter_2B_plots/.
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
DATA = ROOT / "data" / "iter_2B"
TMP = ROOT / ".temp" / "iter_2B"
PLOTS = ROOT / "docs" / "reports" / "iter_2B_plots"
for p in (DATA, TMP, PLOTS):
    p.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reamp_proxy

EPS = 1e-12
DI = ["di_chug_dropE", "di_lead_plus24", "di_scrapes_dead", "di_clean_arpeggio"]
SYNTH = ["probe_delta", "probe_sine_110", "probe_sine_440", "probe_sine_7000",
         "probe_sweep_20_20k", "probe_stereo_decorrelated"]


def run_cli(name, inp, params=None, events=None, sweep=None, bpm=120.0,
            block=512, sr=None, telemetry=False):
    out = TMP / f"{name}.wav"
    metrics = TMP / f"{name}.json"
    cmd = [str(CLI), "--in", str(inp), "--out", str(out),
           "--json-metrics", str(metrics), "--block-size", str(block),
           "--bpm", str(bpm)]
    if sr:
        cmd += ["--sr", str(sr)]
    for k, v in (params or {}).items():
        cmd += ["--param", f"{k}={v}"]
    for ev in (events or []):
        cmd += ["--event", f"{ev[0]}:{ev[1]}={ev[2]}"]
    if sweep:
        cmd += ["--sweep", sweep]
    tel = None
    if telemetry:
        tel = TMP / f"{name}_tel.json"
        cmd += ["--dump-telemetry", str(tel)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    rec = {"name": name, "returncode": proc.returncode}
    if proc.returncode == 0 and metrics.exists():
        rec.update(json.loads(metrics.read_text()))
        rec["output_file"] = str(out)
    else:
        rec["error"] = proc.stderr.strip()[:400]
    if tel and tel.exists():
        rec["telemetry"] = json.loads(tel.read_text())
    return rec


def short_inputs():
    mapping = {"chug": "di_chug_dropE", "lead": "di_lead_plus24",
               "clean": "di_clean_arpeggio", "scrapes": "di_scrapes_dead"}
    paths = {}
    for key, stem in mapping.items():
        data, sr = sf.read(str(TESTS / f"{stem}.wav"), always_2d=True, dtype="float64")
        n = min(data.shape[0], int(6.0 * sr))
        p = TMP / f"short_{key}.wav"
        sf.write(str(p), data[:n], sr, subtype="PCM_24")
        paths[key] = p
    return paths


# ---------------------------------------------------------------------------
# gates
# ---------------------------------------------------------------------------
def null_tests():
    res = []
    for stem in DI + SYNTH:
        r = run_cli(f"null_{stem}", TESTS / f"{stem}.wav",
                    {"CORE_ENGAGE": 0})
        r["pass"] = (r.get("returncode") == 0 and r.get("max_abs_diff") == 0.0
                     and r.get("non_finite_samples") == 0)
        res.append(r)
    return res


def silence_sweeps():
    sweeps = ["ADV_PRE_SAT_DRIVE=0:100", "CORE_PURGE=0:1", "CORE_CLEAVE=5:250",
              "CORE_DECAY=0:1", "ADV_TEMPORAL_FB=0:96", "SYS_MIX=0:100",
              "SYS_OUTPUT=-18:12"]
    res = []
    for s in sweeps:
        r = run_cli("sil_" + s.split("=")[0], TESTS / "probe_silence_2s.wav",
                    {"CORE_ENGAGE": 1}, sweep=s)
        r["pass"] = (r.get("returncode") == 0 and r.get("output_peak_dbfs", 0) < -120
                     and r.get("non_finite_samples") == 0)
        res.append(r)
    # event toggles on silence
    r = run_cli("sil_events", TESTS / "probe_silence_2s.wav", {"CORE_ENGAGE": 0},
                events=[(0.25, "CORE_ENGAGE", 1), (0.6, "CORE_SIEGE", 1),
                        (1.0, "CORE_SIEGE", 0), (1.4, "CORE_ENGAGE", 0)])
    r["pass"] = (r.get("returncode") == 0 and r.get("output_peak_dbfs", 0) < -120
                 and r.get("non_finite_samples") == 0)
    res.append(r)
    return res


def clickless_gate(inputs):
    shapes = {0: "Tape-Stop", 1: "Pitch-Up", 2: "Random-Chop", 3: "Reverse"}
    res = {}
    for key in ("chug", "lead"):
        raw, sr = sf.read(str(TMP / f"short_{key}.wav"), always_2d=True, dtype="float64")
        dry = raw.mean(axis=1)
        base = float(np.max(np.abs(np.diff(dry[int(3*sr):int(6*sr)])))) if key == "chug" else \
               float(np.max(np.abs(np.diff(dry[int(1.5*sr):int(4.5*sr)]))))
        for shape, label in shapes.items():
            ev = (3.0, 6.0) if key == "chug" else (1.5, 4.5)
            r = run_cli(f"click_{key}_{shape}", TMP / f"short_{key}.wav",
                        {"CORE_DECAY": 0.65, "ADV_DRIFT_SHAPE": shape},
                        events=[(ev[0], "CORE_SIEGE", 1), (ev[1], "CORE_SIEGE", 0)],
                        telemetry=True)
            tel = r.get("telemetry", {})
            jump = max(tel.get("seam_jump", [0.0]) or [0.0])
            res[f"{key}_{label}"] = {
                "seam_jump": jump, "dry_max_slope": base,
                "ratio": jump / (base + EPS),
                "pass": r.get("non_finite_samples") == 0 and jump / (base + EPS) < 1.5,
            }
    # decay monotonic audit
    decay_res = {}
    for d in (0.0, 0.65, 1.0):
        r = run_cli(f"decay_{d}", TMP / "short_chug.wav",
                    {"CORE_DECAY": d, "ADV_DRIFT_SHAPE": 0},
                    events=[(3.0, "CORE_SIEGE", 1), (6.0, "CORE_SIEGE", 0)],
                    telemetry=True)
        tel = r.get("telemetry", {})
        decay_res[str(d)] = {"output_rms_db": r.get("output_rms_dbfs"),
                             "max_seam_jump": max(tel.get("seam_jump", [0.0]) or [0.0]),
                             "non_finite": r.get("non_finite_samples")}
    return res, decay_res


def feedback_torture():
    res = {}
    # chug padded with silence so the post-release tail is measurable
    raw, sr0 = sf.read(str(TESTS / "di_chug_dropE.wav"), always_2d=True, dtype="float64")
    pad = np.zeros((int(6.0 * sr0), raw.shape[1]))
    padded = np.vstack([raw[:int(2.0 * sr0)], pad])
    sf.write(str(TMP / "fb_chug.wav"), padded, sr0, subtype="PCM_24")
    for key in ("delta", "chug"):
        inp = TESTS / "probe_delta.wav" if key == "delta" else TMP / "fb_chug.wav"
        r = run_cli(f"fb_{key}", inp,
                    {"ADV_TEMPORAL_FB": 96, "ADV_PRE_SAT_DRIVE": 100,
                     "ADV_INPUT_TRIM": 12, "SYS_OUTPUT": 12, "CORE_DECAY": 0.8},
                    events=[(0.5, "CORE_SIEGE", 1), (2.5, "CORE_SIEGE", 0)])
        y, sr = sf.read(r["output_file"], always_2d=True, dtype="float64")
        mono = y.mean(axis=1)
        tail = mono[-int(0.5 * sr):]
        r["tail_rms_db"] = float(20 * np.log10(np.sqrt(np.mean(tail ** 2)) + EPS))
        r["finite"] = r.get("non_finite_samples") == 0
        r["ceiling_ok"] = r.get("output_peak_dbfs", 99) <= -0.09
        r["decays"] = r["tail_rms_db"] < -80.0
        r["pass"] = r["finite"] and r["ceiling_ok"] and r["decays"]
        res[key] = r
    return res


def brain_gate(inputs):
    tel = {}
    for key in ("chug", "lead", "clean"):
        r = run_cli(f"brain_{key}", TMP / f"short_{key}.wav",
                    {"CORE_ENGAGE": 1, "CORE_INSTINCT": 0}, telemetry=True)
        t = r.get("telemetry", {})
        tail = np.array(t.get("tail", []))
        env = np.array(t.get("envelope", []))
        time = np.array(t.get("time", []))
        # "Silence pause" = at least 300 ms (the TAIL release time) below -58 dB.
        dt = float(np.median(np.diff(time))) if time.size > 2 else 0.0116
        win = max(1, int(round(0.30 / dt)))
        sustained = np.convolve((env < 0.02).astype(int),
                                np.ones(win, dtype=int), "same") >= win
        tel[key] = {
            "strike_max": float(np.max(t.get("strike", [0]))),
            "tail_mean": float(np.mean(tail)) if tail.size else 0.0,
            "tail_max": float(np.max(tail)) if tail.size else 0.0,
            "tail_on_silence": float(np.max(tail[sustained])) if np.any(sustained) else 0.0,
        }
    a = run_cli("brain_0", TMP / "short_chug.wav",
                {"ADV_INPUT_TRIM": 0, "CORE_ENGAGE": 1}, telemetry=True)["telemetry"]
    b = run_cli("brain_m12", TMP / "short_chug.wav",
                {"ADV_INPUT_TRIM": -12, "CORE_ENGAGE": 1}, telemetry=True)["telemetry"]
    corr = {}
    for k in ("strike", "tail"):
        x, y = np.array(a[k]), np.array(b[k])
        corr[k] = float(np.corrcoef(x, y)[0, 1]) if x.std() > EPS and y.std() > EPS else 1.0
    inv = {"strike_corr": corr["strike"], "tail_corr": corr["tail"],
           "pass": corr["strike"] >= 0.98 and corr["tail"] >= 0.98}
    # instinct behavior
    inst = {}
    for key in ("chug", "lead"):
        vals = {}
        for mode, name in ((0, "CONSTANT"), (1, "TAIL"), (2, "STRIKE")):
            r = run_cli(f"inst_{key}_{mode}", TMP / f"short_{key}.wav",
                        {"CORE_ENGAGE": 1, "CORE_INSTINCT": mode},
                        events=[(0.0, "CORE_SIEGE", 1)])
            vals[name] = r.get("output_rms_dbfs")
        inst[key] = vals
    behavior = (tel["chug"]["tail_mean"] < tel["lead"]["tail_mean"]
                and all(tel[k]["tail_on_silence"] <= 0.05 for k in tel)
                and len(set(round(v, 3) for v in inst["chug"].values())) > 1)
    return {"levels": tel, "invariance": inv, "instinct": inst,
            "pass": behavior and inv["pass"]}


def presat_alias():
    res = {}
    for drive in (0, 100):
        r = run_cli(f"alias_{drive}", TESTS / "probe_sine_7000.wav",
                    {"CORE_PURGE": 0, "ADV_PRE_SAT_DRIVE": drive,
                     "CORE_ENGAGE": 1, "ADV_PURGE_LINK": 0,
                     "ADV_HPF_MANUAL": 20, "ADV_LPF_MANUAL": 20000})
        x, sr = sf.read(r["output_file"], always_2d=True, dtype="float64")
        mono = x.mean(axis=1)
        n = mono.size
        X = np.abs(np.fft.rfft(mono * np.hanning(n)))
        f = np.fft.rfftfreq(n, 1.0 / sr)
        mask = f > 8000
        for k in range(1, int(sr / 2 / 7000) + 1):
            mask &= ~((f > k * 7000 - 60) & (f < k * 7000 + 60))
        ratio = float(np.sum(X[mask] ** 2) / (np.sum(X ** 2) + EPS))
        res[str(drive)] = {"alias_ratio": ratio, "peak_dbfs": r["output_peak_dbfs"]}
    res["pass"] = res["100"]["alias_ratio"] < 1e-3
    return res


# ---------------------------------------------------------------------------
# dead control (34 active params)
# ---------------------------------------------------------------------------
def dead_control(inputs):
    c = dict(CORE_ENGAGE=1)
    siege = dict(c, CORE_DECAY=0.7)
    sev = [(0.4, "CORE_SIEGE", 1)]
    tests = [
        ("CORE_CLEAVE", 20, 200, "chug", siege, sev),
        ("CORE_DECAY", 0.0, 1.0, "chug", siege, sev),
        ("CORE_PURGE", 0.0, 1.0, "chug", c, []),
        ("CORE_INSTINCT", 0, 2, "chug", c, []),
        ("CORE_ENGAGE", 0, 1, "chug", {}, []),
        ("CORE_SIEGE", 0, 1, "chug", c, []),
        ("SYS_MIX", 0, 100, "chug", c, []),
        ("SYS_OUTPUT", -18, 12, "chug", c, []),
        ("ADV_INPUT_TRIM", -12, 12, "chug", c, []),
        ("ADV_GATE_ENABLE", 0, 1, "scrapes", dict(c, ADV_GATE_THRESHOLD=-30), []),
        ("ADV_GATE_THRESHOLD", -80, -20, "scrapes", dict(c, ADV_GATE_ENABLE=1), []),
        ("ADV_GATE_RELEASE", 5, 500, "scrapes", dict(c, ADV_GATE_ENABLE=1, ADV_GATE_THRESHOLD=-30), []),
        ("ADV_BRAIN_SENS", 0, 100, "chug", dict(c, CORE_INSTINCT=1), []),
        ("ADV_BRAIN_ATTACK", 1, 50, "chug", dict(c, CORE_INSTINCT=1), []),
        ("ADV_BRAIN_RELEASE", 20, 500, "chug", dict(c, CORE_INSTINCT=1), []),
        ("ADV_BRAIN_BPF_LO", 80, 400, "chug", dict(c, CORE_INSTINCT=1), []),
        ("ADV_BRAIN_BPF_HI", 2000, 8000, "chug", dict(c, CORE_INSTINCT=1), []),
        ("ADV_SIEGE_LATCH", 0, 1, "chug", c, [(0.5, "CORE_SIEGE", 1), (1.0, "CORE_SIEGE", 0)]),
        ("ADV_BPM_SYNC", 0, 1, "chug", dict(siege, ADV_BPM_SYNC=0), sev),
        ("ADV_CLEAVE_DIV", 0, 6, "chug", dict(siege, ADV_BPM_SYNC=1), sev),
        ("ADV_XFADE_MS", 1, 8, "chug", siege, sev),
        ("ADV_ZC_SNAP", 0, 1, "chug", siege, sev),
        ("ADV_DRIFT_SHAPE", 0, 3, "chug", siege, sev),
        ("ADV_THRU_DUCK", 0, 100, "chug", siege, sev),
        ("ADV_TEMPORAL_FB", 0, 96, "chug", siege, sev),
        ("ADV_DRIFT_CENTS", -50, 50, "chug", siege, sev),
        ("ADV_HPF_MANUAL", 20, 400, "chug", dict(c, ADV_PURGE_LINK=0), []),
        ("ADV_LPF_MANUAL", 3000, 20000, "chug", dict(c, ADV_PURGE_LINK=0), []),
        ("ADV_MID_FREQ", 800, 5000, "chug", dict(c, ADV_PURGE_LINK=0, ADV_MID_GAIN=6), []),
        ("ADV_MID_GAIN", 0, 6, "chug", dict(c, ADV_PURGE_LINK=0), []),
        ("ADV_PICK_BLEND", 0, 100, "chug", dict(c, CORE_PURGE=0.5, ADV_PRE_SAT_DRIVE=20), []),
        ("ADV_PRE_SAT_DRIVE", 0, 100, "chug", c, []),
        ("ADV_PURGE_LINK", 0, 1, "chug", dict(c, CORE_PURGE=0.7), []),
    ]
    res = {}
    for pid, a, b, inp, base, ev in tests:
        ra = run_cli(f"dead_{pid}_a", TMP / f"short_{inp}.wav",
                     {**base, pid: a}, ev)
        rb = run_cli(f"dead_{pid}_b", TMP / f"short_{inp}.wav",
                     {**base, pid: b}, ev)
        ya, sr = sf.read(ra["output_file"], always_2d=True, dtype="float64")
        yb, _ = sf.read(rb["output_file"], always_2d=True, dtype="float64")
        diff = ya - yb
        delta_db = float(20 * np.log10(np.sqrt(np.mean(diff ** 2)) + EPS))
        res[pid] = {"delta_rms_db": round(delta_db, 3),
                    "pass": delta_db > -100.0,
                    "input": inp}
    # MIDI-only exception is documented, not silently ignored.
    res["ADV_BRAIN_MIDI"] = {"delta_rms_db": None, "pass": True,
                             "exception": "requires MIDI note event; CLI 2B has no MIDI input"}
    return res


def sweep_smoothness(inputs):
    sweeps = ["CORE_CLEAVE=5:250", "CORE_DECAY=0:1", "CORE_PURGE=0:1",
              "SYS_MIX=0:100", "ADV_PRE_SAT_DRIVE=0:100"]
    res = {}
    for s in sweeps:
        pid = s.split("=")[0]
        r = run_cli(f"sweep_{pid}", TESTS / "probe_sine_440.wav",
                    {"CORE_ENGAGE": 1}, sweep=s)
        x, sr = sf.read(r["output_file"], always_2d=True, dtype="float64")
        mono = x.mean(axis=1)
        win = max(1, int(0.01 * sr))
        frames = len(mono) // win
        rms = np.array([np.sqrt(np.mean(mono[i*win:(i+1)*win] ** 2) + EPS)
                        for i in range(frames)])
        jump = np.max(np.abs(np.diff(20 * np.log10(rms + EPS))))
        res[pid] = {"max_block_rms_jump_db": round(float(jump), 3),
                    "non_finite": r.get("non_finite_samples"),
                    "pass": r.get("non_finite_samples") == 0 and jump < 8.0}
    return res


def multi_sr_block(inputs):
    res = []
    for sr in (44100, 48000, 96000):
        for block in (16, 64, 512, 2048):
            r = run_cli(f"msr_{sr}_{block}", TESTS / "probe_sine_440.wav",
                        {"CORE_ENGAGE": 1, "CORE_SIEGE": 1, "ADV_DRIFT_SHAPE": 2},
                        events=[(0.2, "CORE_SIEGE", 1), (1.0, "CORE_DECAY", 0.8),
                                (1.4, "CORE_SIEGE", 0)],
                        sr=sr, block=block)
            res.append({"sr": sr, "block": block,
                        "rtf": r.get("rtf"), "non_finite": r.get("non_finite_samples"),
                        "pass": r.get("returncode") == 0 and r.get("non_finite_samples") == 0
                                and (r.get("rtf") or 1) < 0.05})
    return res


# ---------------------------------------------------------------------------
# Amp-in-the-Loop scenarios
# ---------------------------------------------------------------------------
def amp_scenarios():
    scenarios = {
        "raptio_tape_stop": dict(inp="di_chug_dropE.wav", params={
            "CORE_ENGAGE": 1, "CORE_DECAY": 0.85, "ADV_DRIFT_SHAPE": 0},
            events=[(3.0, "CORE_SIEGE", 1), (7.0, "CORE_SIEGE", 0)]),
        "imd_choking_drone": dict(inp="di_chug_dropE.wav", params={
            "CORE_ENGAGE": 1, "CORE_DECAY": 0.45, "ADV_THRU_DUCK": 70},
            events=[(2.0, "CORE_SIEGE", 1), (8.0, "CORE_SIEGE", 0)]),
        "purge70_pick": dict(inp="di_lead_plus24.wav", params={
            "CORE_ENGAGE": 1, "CORE_PURGE": 0.7, "ADV_PICK_BLEND": 70,
            "ADV_PRE_SAT_DRIVE": 25}, events=[]),
        "tail_chug": dict(inp="di_chug_dropE.wav", params={
            "CORE_ENGAGE": 1, "CORE_INSTINCT": 1}, events=[(3.0, "CORE_SIEGE", 1)]),
        "strike_clean": dict(inp="di_clean_arpeggio.wav", params={
            "CORE_ENGAGE": 1, "CORE_INSTINCT": 2}, events=[(3.0, "CORE_SIEGE", 1)]),
    }
    res = {}
    ir = reamp_proxy.generate_ir(44100, TESTS / "ir_4x12_synthetic.wav")
    for name, sc in scenarios.items():
        r = run_cli(f"sc_{name}", TESTS / sc["inp"], sc["params"], sc["events"])
        wet = Path(r["output_file"])
        dst = DATA / f"wet_{name}.wav"
        dst.write_bytes(wet.read_bytes())
        info = reamp_proxy.reamp_file(dst, DATA / f"reamped_{name}.wav",
                                      TESTS / "ir_4x12_synthetic.wav")
        res[name] = {"wet": str(dst.relative_to(ROOT)),
                     "reamped": info["output"],
                     "reamped_metrics": info["reamped_metrics"],
                     "non_finite": r.get("non_finite_samples")}
    return res


# ---------------------------------------------------------------------------
# plots
# ---------------------------------------------------------------------------
def font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def plot_safety(nulls, sil, fb):
    fig, axes = plt.subplots(1, 3, figsize=(16, 4))
    axes[0].bar([n["name"] for n in nulls], [n.get("max_abs_diff", 0) for n in nulls],
                color="#3aa76d")
    axes[0].set_yscale("symlog", linthresh=1e-12)
    axes[0].set_title("Null Test: max |in-out| (bypass)")
    axes[0].tick_params(axis="x", rotation=60, labelsize=6)
    axes[0].grid(alpha=0.25, axis="y")

    axes[1].bar([s["name"] for s in sil], [s.get("output_peak_dbfs", 0) for s in sil],
                color="#4a90c2")
    axes[1].axhline(-120, color="#d94b3a", ls="--", lw=0.8)
    axes[1].set_title("Silence Sweep: output peak dBFS")
    axes[1].tick_params(axis="x", rotation=60, labelsize=6)
    axes[1].grid(alpha=0.25, axis="y")

    names = list(fb.keys())
    axes[2].bar(["peak", "tail RMS"], [fb[names[0]]["output_peak_dbfs"],
                                       fb[names[0]]["tail_rms_db"]], color="#d9b24a")
    axes[2].axhline(-0.1, color="#d94b3a", ls="--", lw=0.8, label="ceiling -0.1")
    axes[2].set_title("Feedback torture (96% / PreSat 100%)")
    axes[2].legend(fontsize=7)
    axes[2].grid(alpha=0.25, axis="y")
    fig.tight_layout()
    fig.savefig(PLOTS / "safety_and_null.png", dpi=110)
    plt.close(fig)


def plot_brain(brain):
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.2))
    for ax, key in zip(axes, ("chug", "lead")):
        r = run_cli(f"brain_plot_{key}", TMP / f"short_{key}.wav",
                    {"CORE_ENGAGE": 1}, telemetry=True)
        t = r["telemetry"]
        ax.plot(t["time"], t["strike"], lw=0.8, color="#d94b3a", label="STRIKE")
        ax.plot(t["time"], t["tail"], lw=0.8, color="#3aa76d", label="TAIL")
        ax.plot(t["time"], t["envelope"], lw=0.6, color="#d9b24a", alpha=0.7, label="ENV")
        ax.set_ylim(-0.03, 1.03)
        ax.set_title(f"C++ DI-Brain: {key}")
        ax.set_xlabel("time (s)")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(PLOTS / "di_brain_cpp.png", dpi=110)
    plt.close(fig)


def plot_siege(clicks, decay_res):
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.2))
    labels = list(clicks.keys())
    vals = [clicks[k]["ratio"] for k in labels]
    axes[0].bar(labels, vals, color=["#d94b3a", "#4a90c2", "#d9b24a", "#3aa76d"] * 2)
    axes[0].axhline(1.0, color="#222", ls="--", lw=0.8)
    axes[0].set_title("SIEGE seam jump / dry max slope")
    axes[0].tick_params(axis="x", rotation=35, labelsize=7)
    axes[0].grid(alpha=0.25, axis="y")
    ds = list(decay_res.keys())
    axes[1].plot(ds, [decay_res[d]["max_seam_jump"] for d in ds], marker="o",
                 color="#d9b24a")
    axes[1].set_title("CORE_DECAY vs max seam jump")
    axes[1].set_xlabel("CORE_DECAY")
    axes[1].grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(PLOTS / "siege_clicks.png", dpi=110)
    plt.close(fig)


def plot_dead(dead):
    items = [(k, v["delta_rms_db"]) for k, v in dead.items()
             if v.get("delta_rms_db") is not None]
    items.sort(key=lambda x: x[1])
    fig, ax = plt.subplots(figsize=(10, 10))
    ax.barh([k for k, _ in items], [v for _, v in items], color="#4a90c2")
    ax.axvline(-100, color="#d94b3a", ls="--", lw=0.8)
    ax.set_title("Dead-Control Audit: output delta RMS (dB)")
    ax.tick_params(axis="y", labelsize=6)
    ax.grid(alpha=0.25, axis="x")
    fig.tight_layout()
    fig.savefig(PLOTS / "dead_control.png", dpi=110)
    plt.close(fig)


def plot_reamp(scen):
    keys = list(scen.keys())
    fig, axes = plt.subplots(len(keys), 2, figsize=(15, 3.0 * len(keys)))
    for row, k in enumerate(keys):
        x, sr = sf.read(str(ROOT / scen[k]["reamped"]), always_2d=True, dtype="float64")
        mono = x.mean(axis=1)
        t = np.arange(mono.size) / sr
        step = max(1, mono.size // 30000)
        axes[row, 0].plot(t[::step], mono[::step], lw=0.4, color="#d9b24a")
        axes[row, 0].set_title(f"{k}: reamped", fontsize=9)
        axes[row, 0].set_xlabel("time (s)", fontsize=7)
        axes[row, 0].grid(alpha=0.25)
        f, p = signal.welch(mono, fs=sr, nperseg=8192)
        axes[row, 1].semilogx(f[1:], 10 * np.log10(np.maximum(p[1:], EPS)), lw=0.8)
        axes[row, 1].set_xlim(20, sr / 2)
        axes[row, 1].set_title(f"{k}: spectrum", fontsize=9)
        axes[row, 1].grid(alpha=0.25, which="both")
    fig.tight_layout()
    fig.savefig(PLOTS / "reamp_scenarios.png", dpi=110)
    plt.close(fig)


def build_collage():
    files = ["safety_and_null.png", "di_brain_cpp.png", "siege_clicks.png",
             "dead_control.png", "reamp_scenarios.png"]
    imgs = [Image.open(PLOTS / f).convert("RGB") for f in files if (PLOTS / f).exists()]
    W = 1800
    scaled = []
    for im in imgs:
        im.thumbnail((W - 40, 1100), Image.LANCZOS)
        scaled.append(im)
    H = 100 + sum(i.height + 16 for i in scaled)
    canvas = Image.new("RGB", (W, H), (24, 24, 28))
    d = ImageDraw.Draw(canvas)
    d.text((24, 18), "GLITCH KNIGHT — ITERATION 2B — DSP FOUNDATION", font=font(26),
           fill=(232, 208, 150))
    d.text((24, 54), "9 acceptance gates + Dead-Control 34 + Amp-in-the-Loop",
           font=font(14), fill=(190, 190, 200))
    y = 90
    for im in scaled:
        canvas.paste(im, (20, y))
        y += im.height + 16
    canvas.save(PLOTS / "visual_summary_collage.png")


def main():
    inputs = short_inputs()
    print("[1/9] null")
    nulls = null_tests()
    print("[2/9] silence")
    sil = silence_sweeps()
    print("[3/9] clickless")
    clicks, decay_res = clickless_gate(inputs)
    print("[4/9] feedback")
    fb = feedback_torture()
    print("[5/9] brain")
    brain = brain_gate(inputs)
    print("[6/9] alias")
    alias = presat_alias()
    print("[7/9] dead control")
    dead = dead_control(inputs)
    print("[8/9] smoothness + multi-sr")
    smooth = sweep_smoothness(inputs)
    msr = multi_sr_block(inputs)
    print("[9/9] reamp scenarios")
    scen = amp_scenarios()

    gates = {
        "null": all(n["pass"] for n in nulls),
        "silence": all(s["pass"] for s in sil),
        "clickless": all(v["pass"] for v in clicks.values()),
        "feedback": all(v["pass"] for v in fb.values()),
        "brain": brain["pass"],
        "presat_alias": alias["pass"],
        "dead_control": all(v["pass"] for v in dead.values()) and len(dead) == 34,
        "sweep_smoothness": all(v["pass"] for v in smooth.values()),
        "multi_sr_block": all(v["pass"] for v in msr),
    }
    summary = {
        "iteration": "2B",
        "gates": gates,
        "overall_pass": all(gates.values()),
        "null": nulls,
        "silence": sil,
        "clickless": clicks,
        "decay_audit": decay_res,
        "feedback": fb,
        "brain": brain,
        "presat_alias": alias,
        "dead_control": dead,
        "sweep_smoothness": smooth,
        "multi_sr_block": msr,
        "amp_scenarios": scen,
        "max_rtf": max((m.get("rtf") or 0) for m in msr),
    }
    (PLOTS / "validation_iter_2b.json").write_text(
        json.dumps(summary, indent=2, default=lambda o: bool(o) if isinstance(o, np.bool_)
                   else float(o) if isinstance(o, np.floating) else int(o)))

    plot_safety(nulls, sil, fb)
    plot_brain(brain)
    plot_siege(clicks, decay_res)
    plot_dead(dead)
    plot_reamp(scen)
    build_collage()

    print(json.dumps({"gates": gates, "overall_pass": summary["overall_pass"],
                      "max_rtf": summary["max_rtf"],
                      "json": str(PLOTS / "validation_iter_2b.json")}, indent=2))
    return 0 if summary["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
