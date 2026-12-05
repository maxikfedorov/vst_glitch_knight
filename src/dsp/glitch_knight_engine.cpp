#include "glitch_knight_engine.h"

#include <juce_audio_basics/juce_audio_basics.h>
#include <cmath>

namespace gk
{
void GlitchKnightEngine::prepare (double sampleRate, int maximumBlockSize) noexcept
{
    sampleRate_ = sampleRate > 0.0 ? sampleRate : 44100.0;
    maxBlockSize_ = maximumBlockSize > 0 ? maximumBlockSize : 512;
    reset();
}

void GlitchKnightEngine::reset() noexcept
{
    peakDb_.store (-120.0f, std::memory_order_relaxed);
    rmsDb_.store (-120.0f, std::memory_order_relaxed);
}

void GlitchKnightEngine::processBlock (const float* const* input, float* const* output,
                                       int numChannels, int numSamples,
                                       const ParameterSnapshot& params) noexcept
{
    if (numChannels <= 0 || numSamples <= 0)
        return;

    // Iteration 1B: exact digital pass-through, independent of ENGAGE/params.
    // This proves clean routing and allows Null Test == 0.0.
    double sumSq = 0.0;
    float peak = 0.0f;

    for (int ch = 0; ch < numChannels; ++ch)
    {
        const float* src = input[ch];
        float* dst = output[ch];
        if (src == nullptr || dst == nullptr)
            continue;

        for (int n = 0; n < numSamples; ++n)
        {
            const float x = src[n];
            dst[n] = x;
            const float ax = std::abs (x);
            if (ax > peak)
                peak = ax;
            sumSq += (double) x * (double) x;
        }
    }

    const auto total = (double) numChannels * (double) numSamples;
    const auto rms = total > 0.0 ? std::sqrt (sumSq / total) : 0.0;
    const auto toDb = [] (double v) { return v > 1.0e-12 ? (float) (20.0 * std::log10 (v)) : -200.0f; };

    peakDb_.store (toDb ((double) peak), std::memory_order_relaxed);
    rmsDb_.store (toDb (rms), std::memory_order_relaxed);
    engaged_.store (params.core_engage, std::memory_order_relaxed);
    channels_.store (numChannels, std::memory_order_relaxed);
}
} // namespace gk
