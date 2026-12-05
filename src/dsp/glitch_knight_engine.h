#pragma once

#include <atomic>
#include "parameter_snapshot.h"

namespace gk
{
/** Iteration 1B engine: honest digital pass-through with lock-free telemetry.
    No stage DSP yet; routing, bus handling and atomics are proven here.
*/
class GlitchKnightEngine
{
public:
    void prepare (double sampleRate, int maximumBlockSize) noexcept;
    void reset() noexcept;

    void processBlock (const float* const* input, float* const* output,
                       int numChannels, int numSamples,
                       const ParameterSnapshot& params) noexcept;

    float getPeakDb() const noexcept   { return peakDb_.load (std::memory_order_relaxed); }
    float getRmsDb() const noexcept    { return rmsDb_.load (std::memory_order_relaxed); }
    bool  isEngaged() const noexcept   { return engaged_.load (std::memory_order_relaxed); }
    int   getChannels() const noexcept { return channels_.load (std::memory_order_relaxed); }

private:
    double sampleRate_ = 44100.0;
    int maxBlockSize_ = 512;

    std::atomic<float> peakDb_ { -120.0f };
    std::atomic<float> rmsDb_  { -120.0f };
    std::atomic<bool>  engaged_ { true };
    std::atomic<int>   channels_ { 0 };
};
} // namespace gk
