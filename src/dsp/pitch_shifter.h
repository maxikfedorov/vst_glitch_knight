#pragma once

#include <vector>
#include <cstdint>
#include "bacf_detector.h"

namespace gk
{
/** Stage 2 two-head delay-line pitch shifter.

    - 4-point Lagrange fractional reads
    - complementary raised-cosine crossfade of two heads
    - BACF-SOLA: when the 1-bit autocorrelator is confident, the head
      separation is locked to an integer multiple of the detected period, so
      the two heads read the same waveform phase. This lowers the mean delay
      from ~30-45 ms to ~15-20 ms on single notes and removes the warble,
      while a low confidence falls back to the old fixed window and preserves
      the "dirty Whammy" glitch character.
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
                  float vib2Depth = 0.0f, float vib2Hz = 0.0f,
                  bool enableBacf = true) noexcept;

    float getLatencyMs() const noexcept
    {
        return float (0.75 * double (window_) / sr_ * 1000.0);
    }
    float getConfidence() const noexcept { return bacf_.getConfidence(); }
    float getDetectedPeriodMs() const noexcept { return bacf_.getLagMs(); }

private:
    float readFrac (float lag) const noexcept;

    std::vector<float> ring_;
    int size_ = 0, writePos_ = 0;
    double sr_ = 44100.0;

    float phi_ = 0.0f;
    float window_ = 882.0f;      // W in samples (mean read delay = W/2)
    float ratio_ = 1.0f;
    float vibPhase_ = 0.0f, vib2Phase_ = 0.0f;

    float windowCoeff_ = 0.999f;
    float ratioCoeff_ = 0.999f;

    BacfDetector bacf_;
};
} // namespace gk
