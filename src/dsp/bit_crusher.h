#pragma once

namespace gk
{
/** Stage 2 bit-depth + fractional sample-rate crusher with soft reconstruction. */
class BitCrusher
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (const float* in, float* out, int numSamples,
                  float bitDepth, float srReduce, float mix) noexcept;

private:
    double sr_ = 44100.0;
    float phase_ = 0.0f;
    float held_ = 0.0f;
    float lp_ = 0.0f;
    float bits_ = 16.0f;
    float red_ = 1.0f;
};
} // namespace gk
