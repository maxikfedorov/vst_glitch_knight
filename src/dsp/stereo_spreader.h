#pragma once

#include <vector>
#include "dsp_utils.h"

namespace gk
{
/** Mono-safe M/S stereo widener.

    L = M + S, R = M - S with a 200 Hz high-passed side signal, so
    L + R == 2M exactly for every spread. At spread 0 the output is
    bit-identical on both channels.
*/
class StereoSpreader
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (const float* mono, float* left, float* right,
                  int numSamples, float spread) noexcept;

private:
    float readFrac (float lag) const noexcept;

    std::vector<float> ring_;
    int size_ = 0, writePos_ = 0;
    double sr_ = 44100.0;
    Biquad hp_;
    bool wasZero_ = true;
};
} // namespace gk
