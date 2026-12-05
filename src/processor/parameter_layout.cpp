#include "parameter_layout.h"

namespace gk
{
namespace
{
using Layout = juce::AudioProcessorValueTreeState::ParameterLayout;
using ID = juce::ParameterID;

void addFloat (Layout& l, const juce::String& id, const juce::String& name,
               juce::NormalisableRange<float> range, float def,
               const juce::String& label = {})
{
    l.add (std::make_unique<juce::AudioParameterFloat> (ID { id, 1 }, name, range, def, label));
}

void addLinear (Layout& l, const juce::String& id, const juce::String& name,
                float lo, float hi, float step, float def, const juce::String& label = {})
{
    addFloat (l, id, name, juce::NormalisableRange<float> (lo, hi, step), def, label);
}

void addBool (Layout& l, const juce::String& id, const juce::String& name, bool def)
{
    l.add (std::make_unique<juce::AudioParameterBool> (ID { id, 1 }, name, def));
}

void addChoice (Layout& l, const juce::String& id, const juce::String& name,
                const juce::StringArray& choices, int def)
{
    l.add (std::make_unique<juce::AudioParameterChoice> (ID { id, 1 }, name, choices, def));
}

float raw (const juce::AudioProcessorValueTreeState& s, const char* id) noexcept
{
    const auto* p = s.getRawParameterValue (id);
    return p != nullptr ? p->load (std::memory_order_relaxed) : 0.0f;
}
} // namespace

juce::AudioProcessorValueTreeState::ParameterLayout createParameterLayout()
{
    Layout l;

    // ---------------- CORE ----------------
    juce::NormalisableRange<float> wrathRange (0.0f, 1.0f, 0.0f);
    wrathRange.skew = 1.8f;
    addFloat (l, "CORE_WRATH", "WRATH", wrathRange, 0.50f);

    addLinear (l, "CORE_DISCORD", "DISCORD", 0.0f, 1.0f, 0.0f, 0.50f);

    juce::NormalisableRange<float> cleaveRange (5.0f, 250.0f, 0.01f);
    cleaveRange.setSkewForCentre (40.0f);
    addFloat (l, "CORE_CLEAVE", "CLEAVE", cleaveRange, 60.0f, "ms");

    juce::NormalisableRange<float> decayRange (0.0f, 1.0f, 0.0f);
    decayRange.skew = 2.5f;
    addFloat (l, "CORE_DECAY", "DECAY", decayRange, 0.40f);

    addLinear (l, "CORE_PURGE", "PURGE", 0.0f, 1.0f, 0.0f, 0.30f);

    addChoice (l, "CORE_INSTINCT", "INSTINCT",
               juce::StringArray { "CONSTANT", "TAIL", "STRIKE" }, 0);

    addChoice (l, "CORE_ORDER", "ORDER",
               juce::StringArray { "I. SCREAM", "II. CYBER", "III. SHARD",
                                   "IV. FORGE", "V. VEIL" }, 0);

    addBool (l, "CORE_ENGAGE", "ENGAGE", true);
    addBool (l, "CORE_SIEGE", "SIEGE", false);

    // ---------------- SYS ----------------
    addLinear (l, "SYS_MIX", "Mix", 0.0f, 100.0f, 0.01f, 100.0f, "%");
    addLinear (l, "SYS_OUTPUT", "Output", -18.0f, 12.0f, 0.01f, 0.0f, "dB");

    juce::StringArray midiChannels { "Omni" };
    for (int i = 1; i <= 16; ++i)
        midiChannels.add (juce::String (i));
    addChoice (l, "SYS_MIDI_CHANNEL", "MIDI Channel", midiChannels, 0);

    // ---------------- ADV I — INPUT & BRAIN ----------------
    addLinear (l, "ADV_INPUT_TRIM", "Input Trim", -12.0f, 12.0f, 0.01f, 0.0f, "dB");
    addBool (l, "ADV_GATE_ENABLE", "Input Gate", false);
    addLinear (l, "ADV_GATE_THRESHOLD", "Gate Threshold", -80.0f, -20.0f, 0.1f, -60.0f, "dBFS");
    addLinear (l, "ADV_GATE_RELEASE", "Gate Release", 5.0f, 500.0f, 0.1f, 80.0f, "ms");
    addLinear (l, "ADV_BRAIN_SENS", "Brain Sensitivity", 0.0f, 100.0f, 0.01f, 50.0f, "%");
    addLinear (l, "ADV_BRAIN_ATTACK", "Brain Attack", 1.0f, 50.0f, 0.01f, 5.0f, "ms");
    addLinear (l, "ADV_BRAIN_RELEASE", "Brain Release", 20.0f, 500.0f, 0.1f, 100.0f, "ms");
    addLinear (l, "ADV_BRAIN_BPF_LO", "Brain BPF Low", 80.0f, 400.0f, 0.1f, 150.0f, "Hz");
    addLinear (l, "ADV_BRAIN_BPF_HI", "Brain BPF High", 2000.0f, 8000.0f, 1.0f, 4000.0f, "Hz");
    addBool (l, "ADV_BRAIN_MIDI", "Brain MIDI Mod", false);

    // ---------------- ADV II — TEMPORAL ----------------
    addBool (l, "ADV_SIEGE_LATCH", "SIEGE Latch", false);
    addBool (l, "ADV_BPM_SYNC", "BPM Sync", false);
    addChoice (l, "ADV_CLEAVE_DIV", "Cleave Division",
               juce::StringArray { "1/64", "1/32", "1/32T", "1/16", "1/16T", "1/8", "1/4" }, 3);
    addLinear (l, "ADV_XFADE_MS", "Loop Crossfade", 1.0f, 8.0f, 0.01f, 3.0f, "ms");
    addBool (l, "ADV_ZC_SNAP", "Zero-Crossing Snap", false);
    addChoice (l, "ADV_DRIFT_SHAPE", "Drift Shape",
               juce::StringArray { "Tape-Stop", "Pitch-Up", "Random-Chop", "Reverse" }, 0);
    addLinear (l, "ADV_THRU_DUCK", "Thru / Duck", 0.0f, 100.0f, 0.01f, 50.0f, "%");
    addLinear (l, "ADV_TEMPORAL_FB", "Temporal Feedback", 0.0f, 96.0f, 0.01f, 0.0f, "%");
    addLinear (l, "ADV_DRIFT_CENTS", "Drift Detune", -50.0f, 50.0f, 0.1f, 0.0f, "cents");

    // ---------------- ADV III — MUTATOR ----------------
    addLinear (l, "ADV_PITCH_MIX", "Pitch Mix", 0.0f, 100.0f, 0.01f, 100.0f, "%");
    addBool (l, "ADV_PITCH_SMOOTH", "Smooth Pitch", true);
    addLinear (l, "ADV_PITCH_MICRO", "Pitch Micro", -50.0f, 50.0f, 0.1f, 0.0f, "cents");
    addLinear (l, "ADV_COMB_DELAY", "Comb Delay", 1.5f, 25.0f, 0.01f, 8.0f, "ms");
    addLinear (l, "ADV_COMB_FEEDBACK", "Comb Feedback", 0.0f, 98.5f, 0.01f, 40.0f, "%");
    addLinear (l, "ADV_RING_FS_MORPH", "Ring / FreqShift Morph", 0.0f, 100.0f, 0.01f, 50.0f, "%");
    juce::NormalisableRange<float> bitRange (4.0f, 16.0f, 1.0f);
    bitRange.skew = 0.45f;
    addFloat (l, "ADV_BIT_DEPTH", "Bit Depth", bitRange, 16.0f, "bit");
    juce::NormalisableRange<float> srRange (1.0f, 64.0f, 0.01f);
    srRange.setSkewForCentre (7.0f);
    addFloat (l, "ADV_SR_REDUCE", "Sample-Rate Reduce", srRange, 1.0f, "x");
    addLinear (l, "ADV_CRUSH_MIX", "Crush Mix", 0.0f, 100.0f, 0.01f, 0.0f, "%");
    addBool (l, "ADV_MIDI_PITCH_FOLLOW", "MIDI Pitch Follow", false);

    // ---------------- ADV IV — AMP-PREP ----------------
    addLinear (l, "ADV_HPF_MANUAL", "Manual HPF", 20.0f, 400.0f, 0.1f, 30.0f, "Hz");
    addLinear (l, "ADV_LPF_MANUAL", "Manual LPF", 3000.0f, 20000.0f, 1.0f, 20000.0f, "Hz");
    addLinear (l, "ADV_MID_FREQ", "Mid Focus Freq", 800.0f, 5000.0f, 1.0f, 2200.0f, "Hz");
    addLinear (l, "ADV_MID_GAIN", "Mid Focus Gain", 0.0f, 6.0f, 0.01f, 0.0f, "dB");
    addLinear (l, "ADV_PICK_BLEND", "Pick Blend", 0.0f, 100.0f, 0.01f, 50.0f, "%");
    juce::NormalisableRange<float> driveRange (0.0f, 100.0f, 0.01f);
    driveRange.setSkewForCentre (25.0f);
    addFloat (l, "ADV_PRE_SAT_DRIVE", "Pre-Saturation Drive", driveRange, 0.0f, "%");
    addBool (l, "ADV_PURGE_LINK", "Purge Link", true);

    // ---------------- ADV V — ROUTING & MIDI ----------------
    addChoice (l, "ADV_SIGNAL_ORDER", "Signal Order",
               juce::StringArray { "Temporal -> Mutator", "Mutator -> Temporal" }, 0);
    addLinear (l, "ADV_STEREO_SPREAD", "Stereo Spread", 0.0f, 100.0f, 0.01f, 0.0f, "%");

    juce::StringArray notes;
    for (int n = 0; n <= 127; ++n)
        notes.add (juce::MidiMessage::getMidiNoteName (n, true, true, 3));
    addChoice (l, "ADV_MIDI_NOTE_MIN", "MIDI Note Min", notes, 24);
    addChoice (l, "ADV_MIDI_NOTE_MAX", "MIDI Note Max", notes, 96);
    addLinear (l, "ADV_PITCHBEND_RANGE", "Pitchbend Range", 1.0f, 24.0f, 1.0f, 12.0f, "st");

    return l;
}

void fillSnapshot (const juce::AudioProcessorValueTreeState& s, ParameterSnapshot& o) noexcept
{
    o.core_wrath     = raw (s, "CORE_WRATH");
    o.core_discord   = raw (s, "CORE_DISCORD");
    o.core_cleave_ms = raw (s, "CORE_CLEAVE");
    o.core_decay     = raw (s, "CORE_DECAY");
    o.core_purge     = raw (s, "CORE_PURGE");
    o.core_instinct  = (int) raw (s, "CORE_INSTINCT");
    o.core_order     = (int) raw (s, "CORE_ORDER");
    o.core_engage    = raw (s, "CORE_ENGAGE") > 0.5f;
    o.core_siege     = raw (s, "CORE_SIEGE") > 0.5f;

    o.sys_mix          = raw (s, "SYS_MIX");
    o.sys_output_db    = raw (s, "SYS_OUTPUT");
    o.sys_midi_channel = (int) raw (s, "SYS_MIDI_CHANNEL");

    o.adv_input_trim_db     = raw (s, "ADV_INPUT_TRIM");
    o.adv_gate_enable       = raw (s, "ADV_GATE_ENABLE") > 0.5f;
    o.adv_gate_threshold_db = raw (s, "ADV_GATE_THRESHOLD");
    o.adv_gate_release_ms   = raw (s, "ADV_GATE_RELEASE");
    o.adv_brain_sens        = raw (s, "ADV_BRAIN_SENS");
    o.adv_brain_attack_ms   = raw (s, "ADV_BRAIN_ATTACK");
    o.adv_brain_release_ms  = raw (s, "ADV_BRAIN_RELEASE");
    o.adv_brain_bpf_lo      = raw (s, "ADV_BRAIN_BPF_LO");
    o.adv_brain_bpf_hi      = raw (s, "ADV_BRAIN_BPF_HI");
    o.adv_brain_midi        = raw (s, "ADV_BRAIN_MIDI") > 0.5f;

    o.adv_siege_latch = raw (s, "ADV_SIEGE_LATCH") > 0.5f;
    o.adv_bpm_sync    = raw (s, "ADV_BPM_SYNC") > 0.5f;
    o.adv_cleave_div  = (int) raw (s, "ADV_CLEAVE_DIV");
    o.adv_xfade_ms    = raw (s, "ADV_XFADE_MS");
    o.adv_zc_snap     = raw (s, "ADV_ZC_SNAP") > 0.5f;
    o.adv_drift_shape = (int) raw (s, "ADV_DRIFT_SHAPE");
    o.adv_thru_duck   = raw (s, "ADV_THRU_DUCK");
    o.adv_temporal_fb = raw (s, "ADV_TEMPORAL_FB");
    o.adv_drift_cents = raw (s, "ADV_DRIFT_CENTS");

    o.adv_pitch_mix         = raw (s, "ADV_PITCH_MIX");
    o.adv_pitch_smooth      = raw (s, "ADV_PITCH_SMOOTH") > 0.5f;
    o.adv_pitch_micro       = raw (s, "ADV_PITCH_MICRO");
    o.adv_comb_delay_ms     = raw (s, "ADV_COMB_DELAY");
    o.adv_comb_feedback     = raw (s, "ADV_COMB_FEEDBACK");
    o.adv_ring_fs_morph     = raw (s, "ADV_RING_FS_MORPH");
    o.adv_bit_depth         = (int) raw (s, "ADV_BIT_DEPTH");
    o.adv_sr_reduce         = raw (s, "ADV_SR_REDUCE");
    o.adv_crush_mix         = raw (s, "ADV_CRUSH_MIX");
    o.adv_midi_pitch_follow = raw (s, "ADV_MIDI_PITCH_FOLLOW") > 0.5f;

    o.adv_hpf_manual_hz = raw (s, "ADV_HPF_MANUAL");
    o.adv_lpf_manual_hz = raw (s, "ADV_LPF_MANUAL");
    o.adv_mid_freq_hz   = raw (s, "ADV_MID_FREQ");
    o.adv_mid_gain_db   = raw (s, "ADV_MID_GAIN");
    o.adv_pick_blend    = raw (s, "ADV_PICK_BLEND");
    o.adv_pre_sat_drive = raw (s, "ADV_PRE_SAT_DRIVE");
    o.adv_purge_link    = raw (s, "ADV_PURGE_LINK") > 0.5f;

    o.adv_signal_order    = (int) raw (s, "ADV_SIGNAL_ORDER");
    o.adv_stereo_spread   = raw (s, "ADV_STEREO_SPREAD");
    o.adv_midi_note_min   = (int) raw (s, "ADV_MIDI_NOTE_MIN");
    o.adv_midi_note_max   = (int) raw (s, "ADV_MIDI_NOTE_MAX");
    o.adv_pitchbend_range = raw (s, "ADV_PITCHBEND_RANGE");
}
} // namespace gk
