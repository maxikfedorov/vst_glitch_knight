#pragma once

#include <vector>
#include <cstdint>

namespace gk
{
/** Stage 2 two-head delay-line pitch shifter.

    - 4-point Lagrange fractional reads
    - complementary raised-cosine crossfade of two heads (W/2 apart)
    - adaptive window 20..60 ms, smoothed over ~60 ms
    - ADV_PITCH_SMOOTH: 28 ms (smooth) or 5 ms (stepped) ratio glide
    - optional wow/flutter ratio modulation for VEIL
    Allocation-free process(); buffers are sized in prepare().
*/
class PitchShifter
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (const float* in, float* out, int numSamples,
                  float semitones, float microCents, float pitchMix,
                  bool smooth, float windowMsOverride = 0.0f,
                  float vibDepth = 0.0f, float vibHz = 0.0f,
                  float vib2Depth = 0.0f, float vib2Hz = 0.0f) noexcept;

private:
    float readFrac (float lag) const noexcept;

    std::vector<float> ring_;
    int size_ = 0, writePos_ = 0;
    double sr_ = 44100.0;

    float phi_ = 0.0f;
    float window_ = 882.0f;      // W in samples
    float ratio_ = 1.0f;
    float vibPhase_ = 0.0f, vib2Phase_ = 0.0f;

    float windowCoeff_ = 0.999f;
    float ratioCoeff_ = 0.999f;
};
} // namespace gk
