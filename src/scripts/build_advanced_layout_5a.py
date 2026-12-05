#!/usr/bin/env python3
"""Build the textual Advanced-drawer contract for Iteration 5A.

Output: ``assets/advanced_layout.json`` (text only, zero raster bytes).

The contract is the single source of truth for the 5 tabs, all 41 ``ADV_*``
parameters, the ``SYS_MIDI_CHANNEL`` control, the spotlight circles, the
Alchemical Scroll modes and the geometric bboxes used by the mockup renderer
and by the numeric RFC validator.

Run from the repository root:

    source .venv/bin/activate && python src/scripts/build_advanced_layout_5a.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "advanced_layout.json"

CANVAS = [960, 720]
DRAWER = {
    "x": 14, "y": 348, "w": 932, "h": 360, "radius": 10,
    "header_y": 348, "header_h": 30,
    "content_y": 386, "content_bottom": 700,
    "left": {"x": 22, "y": 386, "w": 148, "tab_h": 60, "gap": 3.5},
    "center": {"x": 184, "y": 386, "w": 434},
    "right": {"x": 634, "y": 386, "w": 304, "h": 314},
    "padding_bottom": 12,
}

# Measured from docs/reports/iter_4C_plots/ui_4c_default_100.png by
# render_advanced_mockup_5a.py (text rows 310..321 and 326..335).
DRAWER_TOP_MEASURED = 348
BAKED_LABEL_BOTTOM = 335

SPOTLIGHT = {
    "veil_top": 48,
    "veil_bottom": DRAWER_TOP_MEASURED,
    "color": "#0D0B09",
    "alpha": 0.42,
    "hole_radius": 35.0,
    "note": (
        "Even-odd mask: circles are punched with addEllipse around the linked "
        "top macro knobs. Radius 35 px ends at y=307.6, leaving the baked "
        "labels at y>=310 untouched. Click-through stays enabled for all 5 knobs."
    ),
}

# Top macro knob centres on the 960x720 canvas (assets/layout.json).
TOP_KNOBS = {
    "CORE_WRATH": [301.862, 272.646],
    "CORE_DISCORD": [391.175, 272.695],
    "CORE_CLEAVE": [480.488, 272.795],
    "CORE_DECAY": [569.801, 272.712],
    "CORE_PURGE": [659.114, 272.724],
}


def knob(pid, label, group, x, y, *, unit, default, decimals=1, hint="",
         rng=None, dim=None, relevance=None, linked=None, w=104, h=78):
    return {
        "id": pid, "type": "knob", "label": label, "group": group,
        "x": x, "y": y, "w": w, "h": h,
        "range": rng, "default": default, "unit": unit, "decimals": decimals,
        "hint": hint, "dim_when": dim, "relevance": relevance or [],
        "linked": linked,
    }


def toggle(pid, label, group, x, y, *, default, on_text="ON", off_text="OFF",
           hint="", w=104, h=78, dim=None, relevance=None):
    return {
        "id": pid, "type": "toggle", "label": label, "group": group,
        "x": x, "y": y, "w": w, "h": h,
        "default": default, "on_text": on_text, "off_text": off_text,
        "hint": hint, "dim_when": dim, "relevance": relevance or [],
    }


def dropdown(pid, label, group, x, y, *, choices, default, hint="",
             w=104, h=78, dim=None, relevance=None):
    return {
        "id": pid, "type": "dropdown", "label": label, "group": group,
        "x": x, "y": y, "w": w, "h": h,
        "choices": choices, "default": default, "hint": hint,
        "dim_when": dim, "relevance": relevance or [],
    }


def segmented(pid, label, group, x, y, *, choices, default, hint="",
              w=104, h=78):
    return {
        "id": pid, "type": "segmented", "label": label, "group": group,
        "x": x, "y": y, "w": w, "h": h,
        "choices": choices, "default": default, "hint": hint,
        "dim_when": None, "relevance": [],
    }


def info(eid, title, body, x, y, w=104, h=78, icon="note"):
    return {
        "id": eid, "type": "info", "title": title, "body": body,
        "x": x, "y": y, "w": w, "h": h, "icon": icon,
    }


def heading(gid, title, x, y, w=434):
    return {"id": gid, "title": title, "x": x, "y": y, "w": w, "h": 13}


# ---------------------------------------------------------------------------
# Tab definitions
# ---------------------------------------------------------------------------
TABS = []

# I. INPUT & BRAIN ----------------------------------------------------------
TABS.append({
    "index": 0, "number": "I", "id": "input_brain", "title": "I. INPUT & BRAIN",
    "subtitle": "Trim, input gate and the DI-Brain detector",
    "scroll_title": "SCROLL I · VOX PRIMA",
    "scroll_caption": "The strike, the tail and the gate",
    "groups": [
        heading("g_input", "INPUT CONDITIONING", 184, 386),
        heading("g_brain", "DI-BRAIN · SPL-DET", 184, 490),
    ],
    "controls": [
        knob("ADV_INPUT_TRIM", "TRIM", "g_input", 184, 402,
             rng=[-12, 12], default=0.0, unit="dB", hint="Input trim ±12 dB"),
        toggle("ADV_GATE_ENABLE", "GATE", "g_input", 294, 402, default=False,
               on_text="ON", off_text="OFF"),
        knob("ADV_GATE_THRESHOLD", "THRESHOLD", "g_input", 404, 402,
             rng=[-80, -20], default=-60.0, unit="dBFS",
             dim={"param": "ADV_GATE_ENABLE", "equals": False}),
        knob("ADV_GATE_RELEASE", "RELEASE", "g_input", 514, 402,
             rng=[5, 500], default=80.0, unit="ms",
             dim={"param": "ADV_GATE_ENABLE", "equals": False}),
        knob("ADV_BRAIN_SENS", "SENS", "g_brain", 184, 506,
             rng=[0, 100], default=50.0, unit="%", decimals=0),
        knob("ADV_BRAIN_ATTACK", "ATTACK", "g_brain", 294, 506,
             rng=[1, 50], default=5.0, unit="ms"),
        knob("ADV_BRAIN_RELEASE", "RELEASE", "g_brain", 404, 506,
             rng=[20, 500], default=100.0, unit="ms"),
        knob("ADV_BRAIN_BPF_LO", "BPF LO", "g_brain", 514, 506,
             rng=[80, 400], default=150.0, unit="Hz", decimals=0),
        knob("ADV_BRAIN_BPF_HI", "BPF HI", "g_brain", 184, 588,
             rng=[2000, 8000], default=4000.0, unit="Hz", decimals=0),
        toggle("ADV_BRAIN_MIDI", "MIDI MOD", "g_brain", 294, 588, default=False,
               on_text="ON", off_text="OFF"),
        info("info_bpf", "BPF BAND", "150 Hz – 4 kHz analysis window",
             404, 588, 214, 78, icon="bracket"),
    ],
    "spotlight": [],
})

# II. TEMPORAL --------------------------------------------------------------
TABS.append({
    "index": 1, "number": "II", "id": "temporal", "title": "II. TEMPORAL",
    "subtitle": "SIEGE loop, drift kinetics and feedback",
    "scroll_title": "SCROLL II · FILUM TEMPORIS",
    "scroll_caption": "The thread cut into runes",
    "groups": [
        heading("g_loop", "LOOP & SYNC", 184, 386),
        heading("g_kinetics", "KINETICS & FEEDBACK", 184, 490),
    ],
    "controls": [
        toggle("ADV_SIEGE_LATCH", "SIEGE MODE", "g_loop", 184, 402,
               default=False, on_text="LATCH", off_text="MOMENT."),
        toggle("ADV_BPM_SYNC", "BPM SYNC", "g_loop", 294, 402, default=False,
               on_text="SYNC", off_text="FREE"),
        dropdown("ADV_CLEAVE_DIV", "CLEAVE DIV", "g_loop", 404, 402,
                 choices=["1/64", "1/32", "1/32T", "1/16", "1/16T", "1/8", "1/4"],
                 default="1/16", w=214,
                 dim={"param": "ADV_BPM_SYNC", "equals": False}),
        knob("ADV_XFADE_MS", "XFADE", "g_kinetics", 184, 506,
             rng=[1, 8], default=3.0, unit="ms"),
        toggle("ADV_ZC_SNAP", "ZC SNAP", "g_kinetics", 294, 506, default=False,
               on_text="ON", off_text="OFF"),
        dropdown("ADV_DRIFT_SHAPE", "DRIFT SHAPE", "g_kinetics", 404, 506,
                 choices=["Tape-Stop", "Pitch-Up", "Random-Chop", "Reverse"],
                 default="Tape-Stop", w=214),
        knob("ADV_THRU_DUCK", "THRU / DUCK", "g_kinetics", 184, 588,
             rng=[0, 100], default=50.0, unit="%", decimals=0),
        knob("ADV_TEMPORAL_FB", "FEEDBACK", "g_kinetics", 294, 588,
             rng=[0, 96], default=0.0, unit="%", decimals=0),
        knob("ADV_DRIFT_CENTS", "DRIFT", "g_kinetics", 404, 588,
             rng=[-50, 50], default=0.0, unit="c", decimals=0),
        info("info_fb", "FB CAP", "≤ 0.96 · tanh in loop", 514, 588,
             104, 78, icon="shield"),
    ],
    "spotlight": ["CORE_CLEAVE", "CORE_DECAY"],
})

# III. MUTATOR --------------------------------------------------------------
TABS.append({
    "index": 2, "number": "III", "id": "mutator", "title": "III. MUTATOR",
    "subtitle": "Pitch, comb, cyber texture and crush",
    "scroll_title": "SCROLL III · SIGILLUM MUTATIONIS",
    "scroll_caption": "A sigil that follows the active Order",
    "groups": [
        heading("g_pitch", "PITCH & COMB", 184, 386),
        heading("g_cyber", "CYBER & CRUSH", 184, 490),
    ],
    "controls": [
        knob("ADV_PITCH_MIX", "PITCH MIX", "g_pitch", 184, 402,
             rng=[0, 100], default=100.0, unit="%", decimals=0),
        toggle("ADV_PITCH_SMOOTH", "PITCH MODE", "g_pitch", 294, 402,
               default=True, on_text="SMOOTH", off_text="STEPPED"),
        knob("ADV_PITCH_MICRO", "MICRO", "g_pitch", 404, 402,
             rng=[-50, 50], default=0.0, unit="c", decimals=0),
        knob("ADV_COMB_DELAY", "COMB", "g_pitch", 514, 402,
             rng=[1.5, 25], default=8.0, unit="ms"),
        knob("ADV_COMB_FEEDBACK", "COMB FB", "g_cyber", 184, 506,
             rng=[0, 98.5], default=40.0, unit="%"),
        knob("ADV_RING_FS_MORPH", "RING ↔ FS", "g_cyber", 294, 506,
             rng=[0, 100], default=50.0, unit="%", decimals=0),
        knob("ADV_BIT_DEPTH", "BITS", "g_cyber", 404, 506,
             rng=[4, 16], default=16.0, unit="bit", decimals=0),
        knob("ADV_SR_REDUCE", "SR REDUCE", "g_cyber", 514, 506,
             rng=[1, 64], default=1.0, unit="×", decimals=0),
        knob("ADV_CRUSH_MIX", "CRUSH MIX", "g_cyber", 184, 588,
             rng=[0, 100], default=0.0, unit="%", decimals=0),
        toggle("ADV_MIDI_PITCH_FOLLOW", "MIDI FOLLOW", "g_cyber", 294, 588,
               default=False, on_text="ON", off_text="OFF"),
        info("info_order", "ORDER AWARENESS",
             "Gold dot marks the controls used by the active Order · all remain editable",
             404, 588, 214, 78, icon="dot"),
    ],
    "spotlight": ["CORE_WRATH", "CORE_DISCORD", "CORE_DECAY"],
})

# IV. AMP-PREP --------------------------------------------------------------
TABS.append({
    "index": 3, "number": "IV", "id": "ampprep", "title": "IV. AMP-PREP",
    "subtitle": "PURGE macro, manual EQ and pick attack",
    "scroll_title": "SCROLL IV · CLYPEUS PURGATIONIS",
    "scroll_caption": "Two heraldic shields close on the spectrum",
    "groups": [
        heading("g_purge", "PURGE MACRO & MANUAL EQ", 184, 386),
        heading("g_drive", "ATTACK & DRIVE", 184, 490),
    ],
    "controls": [
        toggle("ADV_PURGE_LINK", "PURGE LINK", "g_purge", 184, 402,
               default=True, on_text="LINKED", off_text="MANUAL", w=214),
        knob("ADV_HPF_MANUAL", "HPF", "g_purge", 404, 402,
             rng=[20, 400], default=30.0, unit="Hz", decimals=0,
             dim={"param": "ADV_PURGE_LINK", "equals": True},
             linked={"source": "CORE_PURGE", "curve": "hpf 30→280 Hz"}),
        knob("ADV_LPF_MANUAL", "LPF", "g_purge", 514, 402,
             rng=[3000, 20000], default=20000.0, unit="Hz", decimals=0,
             dim={"param": "ADV_PURGE_LINK", "equals": True},
             linked={"source": "CORE_PURGE", "curve": "lpf 18→5.2 kHz"}),
        knob("ADV_MID_FREQ", "MID FREQ", "g_drive", 184, 506,
             rng=[800, 5000], default=2200.0, unit="Hz", decimals=0),
        knob("ADV_MID_GAIN", "MID GAIN", "g_drive", 294, 506,
             rng=[0, 6], default=0.0, unit="dB",
             dim={"param": "ADV_PURGE_LINK", "equals": True},
             linked={"source": "CORE_PURGE", "curve": "bell 0→+4.5 dB"}),
        knob("ADV_PICK_BLEND", "PICK BLEND", "g_drive", 404, 506,
             rng=[0, 100], default=50.0, unit="%", decimals=0),
        knob("ADV_PRE_SAT_DRIVE", "PRE-SAT", "g_drive", 514, 506,
             rng=[0, 100], default=0.0, unit="%", decimals=0),
        info("info_link", "PURGE LINK ACTIVE",
             "HPF · LPF · MID GAIN follow CORE_PURGE; the gold arc shows the effective value",
             184, 588, 434, 78, icon="link"),
    ],
    "spotlight": ["CORE_PURGE"],
})

# V. ROUTING & MIDI ---------------------------------------------------------
TABS.append({
    "index": 4, "number": "V", "id": "routing_midi",
    "title": "V. ROUTING & MIDI",
    "subtitle": "Signal order, stereo spread, note range and CC learn",
    "scroll_title": "SCROLL V · ROSA VIARUM",
    "scroll_caption": "Two chambers, one compass",
    "groups": [
        heading("g_route", "SIGNAL PATH", 184, 386),
        heading("g_midi", "MIDI & TRACKING", 184, 490),
    ],
    "controls": [
        segmented("ADV_SIGNAL_ORDER", "SIGNAL ORDER", "g_route", 184, 402,
                  choices=["Temporal → Mutator", "Mutator → Temporal"],
                  default="Temporal → Mutator", w=214),
        knob("ADV_STEREO_SPREAD", "SPREAD", "g_route", 404, 402,
             rng=[0, 100], default=0.0, unit="%", decimals=0),
        dropdown("SYS_MIDI_CHANNEL", "MIDI CH", "g_route", 514, 402,
                 choices=["Omni"] + [str(i) for i in range(1, 17)],
                 default="Omni"),
        knob("ADV_MIDI_NOTE_MIN", "NOTE MIN", "g_midi", 184, 506,
             rng=[0, 127], default=24.0, unit="", decimals=0,
             hint="C1 (MIDI 24)"),
        knob("ADV_MIDI_NOTE_MAX", "NOTE MAX", "g_midi", 294, 506,
             rng=[0, 127], default=96.0, unit="", decimals=0,
             hint="C7 (MIDI 96)"),
        knob("ADV_PITCHBEND_RANGE", "BEND RANGE", "g_midi", 404, 506,
             rng=[1, 24], default=12.0, unit="st", decimals=0),
        info("info_notes", "PICKUP RANGE", "C1 – C7 · 24…96", 514, 506,
             104, 78, icon="note"),
        info("info_cc", "MIDI CC MAP",
             "Right-click any control to Learn CC · 0 mapped · Clear All CC",
             184, 588, 434, 78, icon="midi"),
    ],
    "spotlight": [],
})

# ---------------------------------------------------------------------------
# Alchemical Scroll specification
# ---------------------------------------------------------------------------
SCROLLS = [
    {
        "tab": "input_brain", "mode": "strike_tail_gate",
        "frame": [642, 420, 930, 692],
        "layers": ["grid", "gate_zone", "di_wave", "gate_threshold",
                    "strike_burst", "tail_flame", "bpf_bracket"],
        "labels": ["STRIKE", "TAIL", "GATE −60 dBFS", "BPF 150 Hz – 4 kHz"],
        "palette": {"bg": "#15120E", "grid": "#292218", "thread": "#E5BE67",
                     "danger": "#C84333", "attack": "#F2B544",
                     "parchment": "#E8DCC4"},
        "math": {
            "wave": "x(t)=pick(t)*exp(-t/0.33)+0.16*sin(2π*3.1t)*exp(-t/0.9)",
            "pick": "gaussian at t=0.07, sigma=0.012",
            "gate": "horizontal line at -60 dBFS; zone below is hatched",
            "bpf": "bracket from 150 Hz to 4 kHz on a decorative log axis",
        },
    },
    {
        "tab": "temporal", "mode": "loop_runic_time",
        "frame": [642, 420, 930, 692],
        "layers": ["grid", "duck_shadow", "feedback_echoes", "thread",
                    "rune_ticks", "hann_arcs", "drift_curve"],
        "labels": ["CLEAVE 60 ms", "XFADE 3.0 ms", "TAPE-STOP", "FB 0 %"],
        "palette": {"bg": "#15120E", "grid": "#292218", "thread": "#E5BE67",
                     "danger": "#C84333", "attack": "#F2B544",
                     "parchment": "#E8DCC4"},
        "math": {
            "cleave_px": "clamp(14, 2.6*cleave_ms, 62)",
            "hann": "seam arc h(x)=sin²(πx/w) over ±xfade_px",
            "drift": "Tape-Stop: y=0.5+0.42*t^1.7; Pitch-Up: 1-t^1.7; "
                      "Random-Chop: quantised pseudo-random steps; Reverse: mirrored ramp",
            "duck": "lower envelope alpha = 0.10 + 0.45*duck",
        },
    },
    {
        "tab": "mutator", "mode": "adaptive_order_sigil",
        "frame": [642, 420, 930, 692],
        "layers": ["grid", "order_glyphs", "main_sigil", "echo_arcs",
                    "legend", "note_badge"],
        "labels": ["I SCREAM", "II CYBER", "III SHARD", "IV FORGE", "V VEIL"],
        "palette": {"bg": "#15120E", "grid": "#292218", "thread": "#E5BE67",
                     "danger": "#C84333", "attack": "#F2B544",
                     "parchment": "#E8DCC4"},
        "math": {
            "scream": "thread splits into two antipodal cinnabar lightning paths; "
                       "echo arcs at +-18/36 px",
            "cyber": "two quadrature phase rings + sidebands + bit staircase",
            "shard": "jagged packet crystals with quantisation grid",
            "forge": "standing string wave with harmonic nodes + note badge",
            "veil": "wavy ribbon with dark memory gaps",
        },
    },
    {
        "tab": "ampprep", "mode": "spectral_shields",
        "frame": [642, 420, 930, 692],
        "layers": ["grid", "log_axis", "sub_hatch", "aliasing_hatch",
                    "response_curve", "shields", "presat_inset", "pick_tap"],
        "labels": ["20 Hz", "2.2 kHz", "20 kHz", "HPF 30", "LPF 20k",
                    "PICK 2.5 kHz"],
        "palette": {"bg": "#15120E", "grid": "#292218", "thread": "#E5BE67",
                     "danger": "#C84333", "attack": "#F2B544",
                     "parchment": "#E8DCC4"},
        "math": {
            "x": "x(f)=x0+(x1-x0)*log10(f/20)/log10(1000)",
            "hpf": "6 dB/oct high-pass at 30 Hz",
            "lpf": "12 dB/oct low-pass at 20 kHz",
            "bell": "peaking +0 dB at 2.2 kHz (default), up to +4.5 dB",
            "pick": "dynamic +3 dB spike at 2.5 kHz",
            "presat": "soft tanh knee inset in the lower-right corner",
        },
    },
    {
        "tab": "routing_midi", "mode": "chambers_compass_notes",
        "frame": [642, 420, 930, 692],
        "layers": ["grid", "chambers", "direction_arrow", "compass_rose",
                    "spread_diamond", "note_tape"],
        "labels": ["TEMPORAL", "MUTATOR", "TEMPORAL → MUTATOR",
                    "SPREAD 0 %", "C1 … C7"],
        "palette": {"bg": "#15120E", "grid": "#292218", "thread": "#E5BE67",
                     "danger": "#C84333", "attack": "#F2B544",
                     "parchment": "#E8DCC4"},
        "math": {
            "chambers": "two rounded alchemical chambers with arched doors",
            "compass": "vertical mono needle at 0 %; diamond half-width = 4+0.42*spread",
            "notes": "tape from C1 to C7, active band 24..96 highlighted",
        },
    },
]

# Vertical grid: the first/last card edges align with the left tab strip and
# the right Scroll panel (both 386..700).
for _tab in TABS:
    for _g in _tab["groups"]:
        if _g["y"] == 490:
            _g["y"] = 498
    for _c in _tab["controls"]:
        if _c["y"] == 506:
            _c["y"] = 514
        elif _c["y"] == 588:
            _c["y"] = 610
        _c["h"] = 90 if _c["y"] == 610 else 88

for _tab in TABS:
    _tab["adv_param_count"] = sum(1 for _c in _tab["controls"]
                                  if _c["id"].startswith("ADV_"))
    _tab["display_param_count"] = sum(
        1 for _c in _tab["controls"]
        if _c["id"].startswith("ADV_") or _c["id"].startswith("SYS_"))

LAYOUT = {
    "schema": 1,
    "iteration": "5A",
    "canvas": CANVAS,
    "total_adv_params": sum(t["adv_param_count"] for t in TABS),
    "total_display_params": sum(t["display_param_count"] for t in TABS),
    "drawer": DRAWER,
    "measurements": {
        "drawer_top_y": DRAWER_TOP_MEASURED,
        "baked_label_bottom_y": BAKED_LABEL_BOTTOM,
        "clearance_px": DRAWER_TOP_MEASURED - BAKED_LABEL_BOTTOM,
        "base_render": "docs/reports/iter_4C_plots/ui_4c_default_100.png",
        "method": "grayscale row profile (>95) in +-55 px columns under the 5 top knobs",
    },
    "spotlight": SPOTLIGHT,
    "top_knobs": TOP_KNOBS,
    "tabs": TABS,
    "scrolls": SCROLLS,
    "theme": {
        "drawer_bg": "#14110D",
        "drawer_panel": "#1A1611",
        "drawer_panel_alt": "#201C16",
        "gold": "#E8D5AA",
        "gold_bright": "#F0C76E",
        "parchment": "#D8C8A8",
        "secondary": "#C4B498",
        "muted": "#8E8068",
        "divider": "#2E271C",
        "danger": "#C84333",
        "attack": "#F2B544",
        "grid": "#292218",
        "scroll_bg": "#15120E",
    },
    "contrast_pairs": [
        {"fg": "#E8D5AA", "bg": "#14110D", "role": "drawer header title"},
        {"fg": "#C4B498", "bg": "#14110D", "role": "drawer header subtitle"},
        {"fg": "#F0C76E", "bg": "#241F18", "role": "active tab"},
        {"fg": "#C4B498", "bg": "#1A1611", "role": "inactive tab"},
        {"fg": "#D8C8A8", "bg": "#1A1611", "role": "control label"},
        {"fg": "#E8D5AA", "bg": "#1A1611", "role": "control value"},
        {"fg": "#E8D5AA", "bg": "#15120E", "role": "scroll title"},
        {"fg": "#C4B498", "bg": "#201C16", "role": "info hint"},
    ],
    "assets_policy": {
        "new_raster_bytes": 0,
        "budget_mb": 3.5,
        "note": "The drawer, controls and all 5 scrolls are 100% vector Path draws in 5B.",
    },
    "radius_contract": {
        "top_bar_bottom": 48,
        "top_knob_label_top": 310,
        "spotlight_hole_radius": 35.0,
        "spotlight_hole_bottom": 272.795 + 35.0,
    },
}


def main() -> None:
    OUT.write_text(json.dumps(LAYOUT, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    n_adv = sum(1 for t in TABS for c in t["controls"]
                if c["id"].startswith("ADV_"))
    print(f"wrote {OUT.relative_to(ROOT)}: {n_adv} ADV params, "
          f"{len(TABS)} tabs, {len(SCROLLS)} scrolls")


if __name__ == "__main__":
    main()
