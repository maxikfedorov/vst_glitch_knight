#pragma once

#include "parameter_snapshot.h"
#include "dsp_utils.h"

namespace gk
{
/** Level-independent transient/sustain detector (SPL DET style).

    STRIKE uses an independent fast/slow attack pair on the BPF'd signal.
    TAIL uses an independent slow/fast release pair, requires no active
    attack, a +9 dB adaptive noise-floor margin and a 45 ms hold, and is
    gated by a two-band spectral tilt so finger-scrape noise does not light a
    false sustain.
*/
class DiBrain
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;
    void process (const float* in, int numSamples, const ParameterSnapshot& p,
                  float* strike, float* tail, float* envelope) noexcept;

    /** Optional MIDI note trigger (only used when ADV_BRAIN_MIDI is on). */
    void noteOn() noexcept { midiEnv_ = 1.0f; }

private:
    double sr_ = 44100.0;
    Biquad bpf_;
    Biquad toneLo_, toneHi_;
    float bpfLo_ = -1.0f, bpfHi_ = -1.0f;
    float attackMs_ = -1.0f, releaseMs_ = -1.0f;

    EnvFollower attFast_, attSlow_;
    EnvFollower relSlow_, relFast_;
    EnvFollower toneLoEnv_, toneHiEnv_;
    EnvFollower strikeSmooth_, strikeHold_, tailSmooth_;
    EnvFollower actEnv_;

    ParamSmoother loSmooth_, hiSmooth_, attSmooth_, relSmooth_, sensSmooth_;
    float midiEnv_ = 0.0f;
    float midiDecay_ = 0.99f;
    float noiseE_ = 0.0f;
    float noiseRelease_ = 0.9999f;
    int holdCounter_ = 0;
    int holdSamples_ = 1;
};
} // namespace gk
