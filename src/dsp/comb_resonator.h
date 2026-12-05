#pragma once

#include <vector>
#include "dsp_utils.h"

namespace gk
{
/** Stage 2 fractional feedback comb / Karplus-Strong resonator.

    Loop: integer delay + first-order Thiran allpass -> one-pole damping LPF ->
    10 Hz DC blocker -> tanh -> feedback. Thiran has unit magnitude at every
    frequency, so the high-frequency decay no longer depends on the fractional
    part of the note period. The loop delay is smoothed; FORGE computes the
    target analytically from the note frequency and the damping-phase delay.
    An optional two-section allpass dispersion cascade adds the metallic
    "tubular" FORGE character without changing the loop tuning.
*/
class CombResonator
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (const float* in, float* out, int numSamples,
                  float delaySamples, float feedback, float dampHz,
                  float drive, float modDepthSamples = 0.0f,
                  float modHz = 0.0f, float dispersion = 0.0f) noexcept;

    void processVariable (const float* in, float* out, int numSamples,
                          const float* delaySamples, float feedback,
                          float dampHz, float drive,
                          float dispersion = 0.0f) noexcept;

private:
    float readInteger (int lag) const noexcept;

    std::vector<float> ring_;
    int size_ = 0, writePos_ = 0;
    double sr_ = 44100.0;
    float dcR_ = 0.999f;

    float delay_ = 0.0f;
    bool initialized_ = false;
    float lp_ = 0.0f;
    float dcx_ = 0.0f, dcy_ = 0.0f;
    float modPhase_ = 0.0f;
    float delayCoeff_ = 0.999f;

    ThiranAllpass thiran_;
    ThiranAllpass disp1_, disp2_;
};
} // namespace gk
