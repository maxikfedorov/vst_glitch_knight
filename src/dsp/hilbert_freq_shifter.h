#pragma once

namespace gk
{
/** Stage 2 quadrature frequency shifter + ring modulator.

    Two allpass chains approximate a 90-degree Hilbert pair using the
    Olli Niemitalo z^-2 sections (one multiply per section). The H1 branch
    carries a single sample delay; H2 does not. For sample rates above
    176.4 kHz a pre-computed 6+6 pair is used so the low-frequency image
    rejection does not collapse at Drop E.

    The ring-modulator branch is taken from H2(x) so it is phase coherent with
    the frequency-shifted branch at intermediate ADV_RING_FS_MORPH positions.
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
    static constexpr int kMaxSections = 6;

    struct AP2
    {
        float a2 = 0.0f;
        float x1 = 0.0f, x2 = 0.0f, y1 = 0.0f, y2 = 0.0f;

        void reset() noexcept { x1 = x2 = y1 = y2 = 0.0f; }
        float process (float x) noexcept
        {
            const float y = a2 * (x + y2) - x2;
            x2 = x1; x1 = x;
            y2 = y1; y1 = y;
            return y;
        }
    };

    double sr_ = 44100.0;
    int sections_ = 4;
    AP2 chainA_[kMaxSections];
    AP2 chainB_[kMaxSections];
    float h1Delay_ = 0.0f;
    float ringPhase_ = 0.0f;
    float shiftPhase_ = 0.0f;
    float lfoPhase_ = 0.0f;
};
} // namespace gk
