#include "safety_limiter.h"
#include "dsp_utils.h"

#include <cmath>
#include <algorithm>

namespace gk
{
void SafetyLimiter::prepare (double) noexcept
{
    ceiling_ = std::pow (10.0f, -0.1f / 20.0f);
    lastPeak_ = 0.0f;
}

void SafetyLimiter::process (float* buffer, int numSamples) noexcept
{
    float peak = 0.0f;
    for (int i = 0; i < numSamples; ++i)
    {
        float x = buffer[i];
        if (! std::isfinite (x))
            x = 0.0f;

        const float a = std::abs (x);
        float y = a;
        if (a > knee_)
            y = knee_ + (ceiling_ - knee_) * fastTanh ((a - knee_) / (ceiling_ - knee_));
        y = std::min (y, ceiling_);
        buffer[i] = std::copysign (y, x);
        peak = std::max (peak, std::abs (buffer[i]));
    }
    lastPeak_ = peak;
}
} // namespace gk
