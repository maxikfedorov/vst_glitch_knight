#pragma once

namespace gk
{
/** Stage 2 quadrature frequency shifter + ring modulator.

    Two 4-section first-order all-pass chains approximate a 90-degree
    Hilbert pair (zero added delay). Positive shift_hz shifts up; the
    upper sideband is selected with I*cos + Q*sin.
*/
class HilbertFreqShifter
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (const float* in, float* out, int numSamples,
                  float ringHz, float shiftHz, float morph,
                  float lfoHz = 0.0f, float lfoDepth = 0.0f) noexcept;

private:
    struct AP
    {
        float a = 0.0f, z = 0.0f;
        float process (float x) noexcept
        {
            const float y = -a * x + z;
            z = x + a * y;
            return y;
        }
    };

    double sr_ = 44100.0;
    AP chainA_[4];
    AP chainB_[4];
    float ringPhase_ = 0.0f;
    float shiftPhase_ = 0.0f;
    float lfoPhase_ = 0.0f;
};
} // namespace gk
