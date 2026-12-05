#include "bit_crusher.h"
#include "dsp_utils.h"

#include <cmath>
#include <algorithm>

namespace gk
{
void BitCrusher::prepare (double sampleRate, int) noexcept
{
    sr_ = sampleRate > 0.0 ? sampleRate : 44100.0;
    reset();
}

void BitCrusher::reset() noexcept
{
    phase_ = 0.0f;
    held_ = 0.0f;
    lp_ = 0.0f;
    bits_ = 16.0f;
    red_ = 1.0f;
}

void BitCrusher::process (const float* in, float* out, int numSamples,
                          float bitDepth, float srReduce, float mix) noexcept
{
    if (numSamples <= 0)
        return;

    const float targetBits = std::min (16.0f, std::max (4.0f, bitDepth));
    const float targetRed = std::min (64.0f, std::max (1.0f, srReduce));
    const float bitsCoeff = float (std::exp (-1.0 / (sr_ * 0.015)));
    const float redCoeff = float (std::exp (-1.0 / (sr_ * 0.015)));
    const float m = clamp01 (mix);

    // Reconstruction one-pole: cutoff scales with the hold rate. At 1x the
    // crusher is bit-quantisation only and the smoother is bypassed.
    const float a = targetRed > 1.0001f
        ? float (std::exp (-0.9 * 3.141592653589793 / targetRed)) : 0.0f;

    for (int n = 0; n < numSamples; ++n)
    {
        bits_ = bitsCoeff * bits_ + (1.0f - bitsCoeff) * targetBits;
        red_  = redCoeff * red_ + (1.0f - redCoeff) * targetRed;

        const float levels = std::pow (2.0f, bits_ - 1.0f);
        const float x = in[n];
        const float q = std::round (x * levels) / levels;

        phase_ += 1.0f / std::max (1.0f, red_);
        if (phase_ >= 1.0f)
        {
            phase_ -= std::floor (phase_);
            held_ = q;
        }

        if (red_ > 1.0001f)
            lp_ = (1.0f - a) * held_ + a * lp_;
        else
            lp_ = held_;

        out[n] = (1.0f - m) * x + m * lp_;
    }
}
} // namespace gk
