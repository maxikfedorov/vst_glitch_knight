#pragma once

#include <vector>

namespace gk
{
/** Stage 2 fractional feedback comb / Karplus-Strong resonator.

    Loop: fractional delay -> one-pole damping LPF -> 10 Hz DC blocker ->
    tanh -> feedback. The loop delay is smoothed; FORGE computes the target
    delay analytically from the note frequency and the damping-phase delay
    (the DC blocker is deliberately left inside the loop).
*/
class CombResonator
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (const float* in, float* out, int numSamples,
                  float delaySamples, float feedback, float dampHz,
                  float drive, float modDepthSamples = 0.0f,
                  float modHz = 0.0f) noexcept;

    void processVariable (const float* in, float* out, int numSamples,
                          const float* delaySamples, float feedback,
                          float dampHz, float drive) noexcept;

private:
    float readFrac (float lag) const noexcept;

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
};
} // namespace gk
