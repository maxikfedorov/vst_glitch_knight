#include "input_stage.h"

namespace gk
{
void InputStage::prepare (double sampleRate, int) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    dc_.prepare (sr_, 20.0f);
    gateEnv_.prepare (sr_, 0.5f, 80.0f);
    trimSmooth_.prepare (sr_, 15.0f, 0.0f);
    thSmooth_.prepare (sr_, 15.0f, -60.0f);
    relSmooth_.prepare (sr_, 15.0f, 80.0f);
    reset();
}

void InputStage::reset() noexcept
{
    dc_.reset();
    gateEnv_.reset();
    gateGain_ = 0.0f;
    gateOpen_ = false;
}

void InputStage::process (const float* in, float* out, int numSamples,
                          const ParameterSnapshot& p) noexcept
{
    trimSmooth_.setTarget (p.adv_input_trim_db);
    thSmooth_.setTarget (p.adv_gate_threshold_db);
    relSmooth_.setTarget (p.adv_gate_release_ms);

    const bool gateOn = p.adv_gate_enable;
    const float release = relSmooth_.next();
    if (std::abs (release - lastReleaseMs_) > 0.05f)
    {
        gateEnv_.prepare (sr_, 0.5f, release);
        lastReleaseMs_ = release;
    }

    const float gainSmoothCoeff = float (std::exp (-1.0 / (sr_ * 0.005)));
    for (int i = 0; i < numSamples; ++i)
    {
        const float trim = dbToGain (trimSmooth_.next());
        float x = dc_.process (in[i]) * trim;

        if (gateOn)
        {
            const float thDb = thSmooth_.next();
            const float openTh = dbToGain (thDb);
            const float closeTh = openTh * dbToGain (-6.0f);
            const float e = gateEnv_.process (x);
            if (e >= openTh) gateOpen_ = true;
            else if (e < closeTh) gateOpen_ = false;
            const float target = gateOpen_ ? 1.0f : 0.0f;
            gateGain_ = gainSmoothCoeff * gateGain_ + (1.0f - gainSmoothCoeff) * target;
        }
        else
        {
            thSmooth_.next();
            gateGain_ = 1.0f;
        }

        out[i] = x * gateGain_;
    }
}
} // namespace gk
