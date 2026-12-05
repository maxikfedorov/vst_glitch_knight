#include "comb_resonator.h"
#include "dsp_utils.h"

#include <cmath>
#include <algorithm>

namespace gk
{
namespace
{
inline float thiranCoeff (float delaySamples, int& integerDelay) noexcept
{
    // Split into integer + fractional part in [0.5, 1.5) for the allpass.
    float d = std::max (1.5f, delaySamples);
    int opt = int (std::floor (d - 0.5f));
    opt = std::max (1, opt);
    const float delta = d - float (opt);   // [0.5, 1.5)
    integerDelay = opt;
    return (1.0f - delta) / (1.0f + delta);
}
} // namespace

void CombResonator::prepare (double sampleRate, int) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    // 30 ms covers 25 ms manual comb plus the 24.3 ms E1 period and margin.
    size_ = int (std::ceil (sr_ * 0.030)) + 16;
    ring_.assign ((size_t) size_, 0.0f);
    dcR_ = float (std::exp (-2.0 * 3.141592653589793 * 10.0 / sr_));
    delayCoeff_ = float (std::exp (-1.0 / (sr_ * 0.015)));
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
    thiran_.reset();
    disp1_.reset();
    disp2_.reset();
}

float CombResonator::readInteger (int lag) const noexcept
{
    int idx = writePos_ - lag;
    if (idx < 0) idx += size_;
    return ring_[(size_t) idx];
}

void CombResonator::process (const float* in, float* out, int numSamples,
                             float delaySamples, float feedback, float dampHz,
                             float drive, float modDepthSamples,
                             float modHz, float dispersion) noexcept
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
    const float dispA = std::min (0.75f, std::max (0.0f, 0.55f * dispersion));
    disp1_.a = dispA;
    disp2_.a = dispA;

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

        int opt = 1;
        thiran_.a = thiranCoeff (d, opt);

        const float s = readInteger (opt);
        const float y = thiran_.process (s);
        float z = y;
        if (dispA > 0.0f)
            z = disp2_.process (disp1_.process (z));
        out[n] = z;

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
                                     float dampHz, float drive,
                                     float dispersion) noexcept
{
    if (numSamples <= 0)
        return;

    const float fb = std::min (0.985f, std::max (0.0f, feedback));
    const float a = float (std::exp (-2.0 * 3.141592653589793
                                     * std::max (100.0f, dampHz) / sr_));
    const float drv = std::max (0.1f, drive);
    const float dispA = std::min (0.75f, std::max (0.0f, 0.55f * dispersion));
    disp1_.a = dispA;
    disp2_.a = dispA;

    for (int n = 0; n < numSamples; ++n)
    {
        const float d = std::min (float (size_ - 4),
                                  std::max (2.0f, delaySamples[n]));
        int opt = 1;
        thiran_.a = thiranCoeff (d, opt);

        const float s = readInteger (opt);
        const float y = thiran_.process (s);
        float z = y;
        if (dispA > 0.0f)
            z = disp2_.process (disp1_.process (z));
        out[n] = z;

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
