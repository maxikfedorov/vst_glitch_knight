#include "bit_crusher.h"
#include "dsp_utils.h"

#include <cmath>
#include <algorithm>

namespace gk
{
namespace
{
inline float polyBlep (float t, float dt) noexcept
{
    // Post-discontinuity half of the BLEP residual. Correcting after the step
    // is enough to remove most of the naive S&H aliasing and needs no lookahead.
    if (dt <= 0.0f || t >= dt)
        return 0.0f;
    const float x = t / dt;
    return x + x - x * x - 1.0f;
}
} // namespace

void BitCrusher::prepare (double sampleRate, int) noexcept
{
    sr_ = sampleRate > 0.0 ? sampleRate : 44100.0;
    recon_.setLowpass (sr_, 12000.0f, 0.85f);
    reset();
}

void BitCrusher::reset() noexcept
{
    phase_ = 0.0f;
    held_ = 0.0f;
    prev_ = 0.0f;
    pendingStep_ = 0.0f;
    bits_ = 16.0f;
    red_ = 1.0f;
    recon_.reset();
    reconHz_ = -1.0f;
    reconCounter_ = 0;
}

float BitCrusher::nextRand() noexcept
{
    uint32_t x = rng_;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    rng_ = x;
    return float (x & 0x00FFFFFFu) / float (0x01000000u);
}

void BitCrusher::process (const float* in, float* out, int numSamples,
                          float bitDepth, float srReduce, float mix,
                          bool smooth, float chaos) noexcept
{
    if (numSamples <= 0)
        return;

    const float targetBits = std::min (16.0f, std::max (4.0f, bitDepth));
    const float targetRed = std::min (64.0f, std::max (1.0f, srReduce));
    const float bitsCoeff = float (std::exp (-1.0 / (sr_ * 0.015)));
    const float redCoeff = float (std::exp (-1.0 / (sr_ * 0.015)));
    const float m = clamp01 (mix);
    const float jitter = std::min (0.04f, std::max (0.0f, chaos * 0.04f));

    for (int n = 0; n < numSamples; ++n)
    {
        bits_ = bitsCoeff * bits_ + (1.0f - bitsCoeff) * targetBits;
        red_  = redCoeff * red_ + (1.0f - redCoeff) * targetRed;

        const float levels = std::pow (2.0f, bits_ - 1.0f);
        const float x = in[n];
        const float q = std::round (x * levels) / levels;

        float dt = 1.0f / std::max (1.0f, red_);
        if (jitter > 0.0f)
            dt *= 1.0f + jitter * (nextRand() * 2.0f - 1.0f);
        dt = std::max (1.0f / 80.0f, dt);

        phase_ += dt;
        if (phase_ >= 1.0f)
        {
            phase_ -= std::floor (phase_);
            prev_ = held_;
            held_ = q;
            pendingStep_ = smooth ? 0.0f : (held_ - prev_);
        }
        else if (phase_ >= dt)
        {
            pendingStep_ = 0.0f;
        }

        float y;
        if (smooth)
        {
            // Quadratic Bezier through old -> midpoint -> new.
            const float u = phase_;
            const float p0 = prev_;
            const float p1 = 0.5f * (prev_ + held_);
            const float p2 = held_;
            const float iu = 1.0f - u;
            y = iu * iu * p0 + 2.0f * iu * u * p1 + u * u * p2;
        }
        else
        {
            y = held_ + pendingStep_ * polyBlep (phase_, dt);
        }

        if (red_ > 1.0001f)
        {
            const float fc = std::min (12000.0f,
                std::max (800.0f, 0.45f * float (sr_) / red_));
            if (std::abs (fc - reconHz_) > 0.01f * std::max (fc, 1.0f)
                || ++reconCounter_ >= 32)
            {
                recon_.setLowpass (sr_, fc, 0.85f);
                reconHz_ = fc;
                reconCounter_ = 0;
            }
            y = recon_.process (y);
        }

        out[n] = (1.0f - m) * x + m * y;
    }
}
} // namespace gk
