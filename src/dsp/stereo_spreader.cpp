#include "stereo_spreader.h"

#include <cmath>
#include <algorithm>

namespace gk
{
void StereoSpreader::prepare (double sampleRate, int) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    size_ = int (std::ceil (sr_ * 0.010)) + 16;
    ring_.assign ((size_t) size_, 0.0f);
    hp_.setHighpass (sr_, 200.0f, 0.7071f);
    reset();
}

void StereoSpreader::reset() noexcept
{
    std::fill (ring_.begin(), ring_.end(), 0.0f);
    writePos_ = 0;
    hp_.reset();
    wasZero_ = true;
}

float StereoSpreader::readFrac (float lag) const noexcept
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

void StereoSpreader::process (const float* mono, float* left, float* right,
                              int numSamples, float spread) noexcept
{
    if (numSamples <= 0)
        return;

    const float k = clamp01 (spread);
    if (k <= 1.0e-9f)
    {
        std::copy (mono, mono + numSamples, left);
        std::copy (mono, mono + numSamples, right);
        if (! wasZero_)
        {
            hp_.reset();
            wasZero_ = true;
        }
        return;
    }

    if (wasZero_)
    {
        hp_.reset();
        wasZero_ = false;
    }

    const float delay = (0.5f + 5.5f * k) * 0.001f * float (sr_);
    const float sideGain = 0.5f * k;

    for (int n = 0; n < numSamples; ++n)
    {
        ring_[(size_t) writePos_] = mono[n];
        const float delayed = readFrac (delay);
        const float side = hp_.process (delayed - mono[n]) * sideGain;
        left[n] = mono[n] + side;
        right[n] = mono[n] - side;
        writePos_ = (writePos_ + 1) % size_;
    }
}
} // namespace gk
