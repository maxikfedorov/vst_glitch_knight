#include "comb_resonator.h"
#include "dsp_utils.h"

#include <cmath>
#include <algorithm>

namespace gk
{
void CombResonator::prepare (double sampleRate, int) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    // 30 ms covers 25 ms manual comb plus the 24.3 ms E1 period and margin.
    size_ = int (std::ceil (sr_ * 0.030)) + 16;
    ring_.assign ((size_t) size_, 0.0f);
    dcR_ = float (std::exp (-2.0 * 3.141592653589793 * 10.0 / sr_));
    delayCoeff_ = float (std::exp (-1.0 / (sr_ * 0.030)));
    reset();
}

void CombResonator::reset() noexcept
{
    std::fill (ring_.begin(), ring_.end(), 0.0f);
    writePos_ = 0;
    delay_ = 0.0f;
    initialized_ = false;
    lp_ = 0.0f;
    dcx_ = dcy_ = 0.0f;
    modPhase_ = 0.0f;
}

float CombResonator::readFrac (float lag) const noexcept
{
    float pos = float (writePos_) - lag;
    while (pos < 0.0f) pos += float (size_);
    while (pos >= float (size_)) pos -= float (size_);
    const int i = int (std::floor (pos));
    const float t = pos - float (i);

    // 6-point Lagrange (nodes -2..3) keeps the loop tuning accurate at E4.
    float y = 0.0f;
    for (int k = -2; k <= 3; ++k)
    {
        float c = 1.0f;
        for (int j = -2; j <= 3; ++j)
            if (j != k)
                c *= (t - float (j)) / float (k - j);
        y += c * ring_[(size_t) ((i + k + size_) % size_)];
    }
    return y;
}

void CombResonator::process (const float* in, float* out, int numSamples,
                             float delaySamples, float feedback, float dampHz,
                             float drive, float modDepthSamples,
                             float modHz) noexcept
{
    if (numSamples <= 0)
        return;

    const float fb = std::min (0.985f, std::max (0.0f, feedback));
    const float a = float (std::exp (-2.0 * 3.141592653589793
                                     * std::max (100.0f, dampHz) / sr_));
    const float drv = std::max (0.1f, drive);
    const float twoPi = 6.283185307179586f;
    const float target = std::min (float (size_ - 4),
                                   std::max (2.0f, delaySamples));

    if (! initialized_)
    {
        delay_ = target;
        initialized_ = true;
    }

    for (int n = 0; n < numSamples; ++n)
    {
        delay_ = delayCoeff_ * delay_ + (1.0f - delayCoeff_) * target;
        const float mod = modDepthSamples > 0.0f
            ? modDepthSamples * std::sin (modPhase_) : 0.0f;
        const float d = std::min (float (size_ - 4),
                                  std::max (2.0f, delay_ + mod));

        ring_[(size_t) writePos_] = in[n];
        const float y = readFrac (d);
        out[n] = y;

        lp_ = (1.0f - a) * y + a * lp_;
        const float dc = lp_ - dcx_ + dcR_ * dcy_;
        dcx_ = lp_;
        dcy_ = dc;

        const float inject = std::tanh (drv * dc) / drv;
        ring_[(size_t) writePos_] = in[n] + fb * inject;
        writePos_ = (writePos_ + 1) % size_;

        modPhase_ += twoPi * modHz / float (sr_);
        if (modPhase_ > twoPi) modPhase_ -= twoPi;
    }
}

void CombResonator::processVariable (const float* in, float* out, int numSamples,
                                     const float* delaySamples, float feedback,
                                     float dampHz, float drive) noexcept
{
    if (numSamples <= 0)
        return;

    const float fb = std::min (0.985f, std::max (0.0f, feedback));
    const float a = float (std::exp (-2.0 * 3.141592653589793
                                     * std::max (100.0f, dampHz) / sr_));
    const float drv = std::max (0.1f, drive);

    for (int n = 0; n < numSamples; ++n)
    {
        const float d = std::min (float (size_ - 4),
                                  std::max (2.0f, delaySamples[n]));
        ring_[(size_t) writePos_] = in[n];
        const float y = readFrac (d);
        out[n] = y;

        lp_ = (1.0f - a) * y + a * lp_;
        const float dc = lp_ - dcx_ + dcR_ * dcy_;
        dcx_ = lp_;
        dcy_ = dc;

        const float inject = std::tanh (drv * dc) / drv;
        ring_[(size_t) writePos_] = in[n] + fb * inject;
        writePos_ = (writePos_ + 1) % size_;
    }
}
} // namespace gk
