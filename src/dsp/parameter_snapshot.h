#pragma once

namespace gk
{
/** Flat POD snapshot of all APVTS values, filled once per block.
    Must stay free of juce::String / containers: safe for the audio thread.
*/
struct ParameterSnapshot
{
    // CORE
    float core_wrath       = 0.50f;
    float core_discord     = 0.50f;
    float core_cleave_ms   = 60.0f;
    float core_decay       = 0.40f;
    float core_purge       = 0.30f;
    int   core_instinct    = 0;      // 0 CONSTANT, 1 TAIL, 2 STRIKE
    int   core_order       = 0;      // 0..4
    bool  core_engage      = true;
    bool  core_siege       = false;

    // SYS
    float sys_mix          = 100.0f;
    float sys_output_db    = 0.0f;
    int   sys_midi_channel = 0;      // 0 = Omni, 1..16

    // ADV I - INPUT & BRAIN
    float adv_input_trim_db     = 0.0f;
    bool  adv_gate_enable       = false;
    float adv_gate_threshold_db = -60.0f;
    float adv_gate_release_ms   = 80.0f;
    float adv_brain_sens        = 50.0f;
    float adv_brain_attack_ms   = 5.0f;
    float adv_brain_release_ms  = 100.0f;
    float adv_brain_bpf_lo      = 150.0f;
    float adv_brain_bpf_hi      = 4000.0f;
    bool  adv_brain_midi        = false;

    // ADV II - TEMPORAL
    bool  adv_siege_latch   = false;
    bool  adv_bpm_sync      = false;
    int   adv_cleave_div    = 3;     // index in ADV_CLEAVE_DIV
    float adv_xfade_ms      = 3.0f;
    bool  adv_zc_snap       = true;
    int   adv_drift_shape   = 0;
    float adv_thru_duck     = 50.0f;
    float adv_temporal_fb   = 0.0f;
    float adv_drift_cents   = 0.0f;

    // ADV III - MUTATOR
    float adv_pitch_mix         = 100.0f;
    bool  adv_pitch_smooth      = true;
    float adv_pitch_micro       = 0.0f;
    float adv_comb_delay_ms     = 8.0f;
    float adv_comb_feedback     = 40.0f;
    float adv_ring_fs_morph     = 50.0f;
    int   adv_bit_depth         = 16;
    float adv_sr_reduce         = 1.0f;
    float adv_crush_mix         = 0.0f;
    bool  adv_midi_pitch_follow = false;

    // ADV IV - AMP-PREP
    float adv_hpf_manual_hz = 30.0f;
    float adv_lpf_manual_hz = 20000.0f;
    float adv_mid_freq_hz   = 2200.0f;
    float adv_mid_gain_db   = 0.0f;
    float adv_pick_blend    = 50.0f;
    float adv_pre_sat_drive = 0.0f;
    bool  adv_purge_link    = true;

    // ADV V - ROUTING & MIDI
    int   adv_signal_order      = 0;
    float adv_stereo_spread     = 0.0f;
    int   adv_midi_note_min     = 24;
    int   adv_midi_note_max     = 96;
    float adv_pitchbend_range   = 12.0f;
};
} // namespace gk
