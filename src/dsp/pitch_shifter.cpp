#include "pitch_shifter.h"
#include "dsp_utils.h"

#include <cmath>
#include <algorithm>

namespace gk
{
void PitchShifter::prepare (double sampleRate, int) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    size_ = int (std::ceil (sr_ * 0.080)) + 16;
    ring_.assign ((size_t) size_, 0.0f);

    windowCoeff_ = float (std::exp (-1.0 / (sr_ * 0.060)));
    reset();
}

void PitchShifter::reset() noexcept
{
    std::fill (ring_.begin(), ring_.end(), 0.0f);
    writePos_ = 0;
    phi_ = 0.0f;
    ratio_ = 1.0f;
    window_ = float (sr_ * 0.020);
    vibPhase_ = vib2Phase_ = 0.0f;
}

float PitchShifter::readFrac (float lag) const noexcept
{
    float pos = float (writePos_) - lag;
    while (pos < 0.0f) pos += float (size_);
    while (pos >= float (size_)) pos -= float (size_);
    const int i = int (std::floor (pos));
    const float t = pos - float (i);
    const int im1 = (i - 1 + size_) % size_;
    const int i0  = i % size_;
    const int i1  = (i + 1) % size_;
    const int i2  = (i + 2) % size_;
    const float c0 = -t * (t - 1.0f) * (t - 2.0f) / 6.0f;
    const float c1 = (t + 1.0f) * (t - 1.0f) * (t - 2.0f) / 2.0f;
    const float c2 = -(t + 1.0f) * t * (t - 2.0f) / 2.0f;
    const float c3 = (t + 1.0f) * t * (t - 1.0f) / 6.0f;
    return c0 * ring_[(size_t) im1] + c1 * ring_[(size_t) i0]
         + c2 * ring_[(size_t) i1] + c3 * ring_[(size_t) i2];
}

void PitchShifter::process (const float* in, float* out, int numSamples,
                            float semitones, float microCents, float pitchMix,
                            bool smooth, float windowMsOverride,
                            float vibDepth, float vibHz,
                            float vib2Depth, float vib2Hz) noexcept
{
    if (numSamples <= 0)
        return;

    const float targetSemis = semitones + microCents / 100.0f;
    const float targetRatio = std::pow (2.0f, targetSemis / 12.0f);
    const float baseWindowMs = windowMsOverride > 0.0f
        ? windowMsOverride
        : std::min (60.0f, std::max (20.0f, 20.0f + 4.0f * std::abs (semitones)));
    const float targetWindow = std::max (16.0f, baseWindowMs * 0.001f * float (sr_));
    const float ratioTime = smooth ? 0.028f : 0.005f;
    const float ratioCoeff = float (std::exp (-1.0 / (sr_ * ratioTime)));
    const float twoPi = 6.283185307179586f;
    const float mix = clamp01 (pitchMix);

    for (int n = 0; n < numSamples; ++n)
    {
        ratio_  = ratioCoeff * ratio_ + (1.0f - ratioCoeff) * targetRatio;
        window_ = windowCoeff_ * window_ + (1.0f - windowCoeff_) * targetWindow;

        const float vib = 1.0f + vibDepth * std::sin (vibPhase_)
                               + vib2Depth * std::sin (vib2Phase_);
        const float r = ratio_ * vib;

        ring_[(size_t) writePos_] = in[n];

        const float W = window_;
        const float D0 = 0.75f * W;
        const float phi2 = phi_ >= 0.5f ? phi_ - 0.5f : phi_ + 0.5f;
        const float lag1 = D0 + (phi_ - 0.5f) * W;
        const float lag2 = D0 + (phi2 - 0.5f) * W;
        const float w1 = 0.5f * (1.0f - std::cos (twoPi * phi_));
        const float w2 = 1.0f - w1;

        const float shifted = w1 * readFrac (lag1) + w2 * readFrac (lag2);
        out[n] = (1.0f - mix) * in[n] + mix * shifted;

        float nextPhi = phi_ + (1.0f - r) / std::max (16.0f, W);
        if (nextPhi >= 1.0f) nextPhi -= 1.0f;
        else if (nextPhi < 0.0f) nextPhi += 1.0f;
        phi_ = nextPhi;

        vibPhase_ += twoPi * vibHz / float (sr_);
        if (vibPhase_ > twoPi) vibPhase_ -= twoPi;
        vib2Phase_ += twoPi * vib2Hz / float (sr_);
        if (vib2Phase_ > twoPi) vib2Phase_ -= twoPi;

        writePos_ = (writePos_ + 1) % size_;
    }
}
} // namespace gk
