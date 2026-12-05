#pragma once

#include <vector>
#include <cstdint>
#include "parameter_snapshot.h"
#include "dsp_utils.h"

namespace gk
{
/** Stage 1: SIEGE temporal core (freeze/stutter, drift, thru-duck, feedback). */
class TemporalCore
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (const float* in, float* out, int numSamples,
                  const ParameterSnapshot& p, const float* envelope,
                  double bpm) noexcept;

    bool isSiegeActive() const noexcept { return engaged_ || siegeGain_ > 0.0f; }
    float getMaxSeamJump() const noexcept { return maxSeamJump_; }
    int   getSeamCount() const noexcept { return seamCount_; }

private:
    float readRaw (float pos) const noexcept;
    float readHead (float pos) const noexcept;
    float wrapPos (float pos) const noexcept;
    int   computeLoopLength (float cleaveMs, int div, bool bpmSync, double bpm) const noexcept;
    void  capture (float cleaveMs, int div, bool bpmSync, double bpm, bool zcSnap) noexcept;
    float nextRand() noexcept;
    float estimatePeriod (const float* buf, int n, float& confidence) const noexcept;

    double sr_ = 44100.0;
    std::vector<float> history_, loop_, fbBuf_;
    int ringSize_ = 0, writePos_ = 0, loopLen_ = 0;
    int fbWrite_ = 0;

    bool engaged_ = false, releasing_ = false, latched_ = false;
    bool prevSiege_ = false;
    float siegeGain_ = 0.0f;
    float heldTime_ = 0.0f;
    float headA_ = 0.0f, headB_ = 0.0f, grainT_ = 0.0f;
    bool grainActive_ = false;

    DCBlocker fbDc_;
    float fbLp_ = 0.0f;
    float xfade_ = 3.0f;
    float maxSeamJump_ = 0.0f, prevOut_ = 0.0f;
    int seamCount_ = 0;
    int skipSeam_ = 0;

    ParamSmoother cleaveS_, decayS_, xfadeS_, centsS_, duckS_, fbS_;
    uint32_t rng_ = 0x12345678u;
};
} // namespace gk
