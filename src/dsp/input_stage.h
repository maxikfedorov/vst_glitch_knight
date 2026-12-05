#pragma once

#include "parameter_snapshot.h"
#include "dsp_utils.h"

namespace gk
{
/** Stage 0: DC-blocker (20 Hz), Input Trim, hysteresis Input Gate. */
class InputStage
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;
    void process (const float* in, float* out, int numSamples,
                  const ParameterSnapshot& p) noexcept;

    float getGateGain() const noexcept { return gateGain_; }

private:
    double sr_ = 44100.0;
    DCBlocker dc_;
    EnvFollower gateEnv_;
    ParamSmoother trimSmooth_, thSmooth_, relSmooth_;
    float gateGain_ = 0.0f;
    bool gateOpen_ = false;
    float lastReleaseMs_ = -1.0f;
};
} // namespace gk
