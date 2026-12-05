#pragma once

#include "parameter_snapshot.h"
#include "dsp_utils.h"

namespace gk
{
/** Level-independent differential transient/sustain detector. */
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
    float bpfLo_ = -1.0f, bpfHi_ = -1.0f;
    float attackMs_ = -1.0f, releaseMs_ = -1.0f;

    EnvFollower fastEnv_, slowEnv_, strikeSmooth_, strikeHold_, tailSmooth_;
    EnvFollower actEnv_;
    RefFollower slowRef_, actRef_;

    ParamSmoother loSmooth_, hiSmooth_, attSmooth_, relSmooth_, sensSmooth_;
    float midiEnv_ = 0.0f;
    float midiDecay_ = 0.99f;
};
} // namespace gk
