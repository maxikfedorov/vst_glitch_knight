#include "hilbert_freq_shifter.h"
#include "dsp_utils.h"

#include <cmath>

namespace gk
{
namespace
{
constexpr float kChainA[4] = {
    0.69238777780532836914f, 0.93606543229594421387f,
    0.98822952268600463867f, 0.99874884527397155762f
};
constexpr float kChainB[4] = {
    0.40219211624260711670f, 0.85617108824249267578f,
    0.97229095456504821777f, 0.99528847912788391113f
};
constexpr float kTwoPi = 6.283185307179586f;
} // namespace

void HilbertFreqShifter::prepare (double sampleRate, int) noexcept
{
    sr_ = sampleRate > 0.0 ? sampleRate : 44100.0;
    for (int k = 0; k < 4; ++k)
    {
        chainA_[k].a = kChainA[k];
        chainB_[k].a = kChainB[k];
    }
    reset();
}

void HilbertFreqShifter::reset() noexcept
{
    for (int k = 0; k < 4; ++k)
    {
        chainA_[k].z = 0.0f;
        chainB_[k].z = 0.0f;
    }
    ringPhase_ = shiftPhase_ = lfoPhase_ = 0.0f;
}

void HilbertFreqShifter::process (const float* in, float* out, int numSamples,
                                  float ringHz, float shiftHz, float morph,
                                  float lfoHz, float lfoDepth) noexcept
{
    if (numSamples <= 0)
        return;

    const float m = clamp01 (morph);
    const float sr = float (sr_);
    constexpr float sqrt2 = 1.4142135623730951f;

    for (int i = 0; i < numSamples; ++i)
    {
        const float x = in[i];

        float qa = x;
        for (int k = 0; k < 4; ++k) qa = chainA_[k].process (qa);
        float qb = x;
        for (int k = 0; k < 4; ++k) qb = chainB_[k].process (qb);

        const float lfo = lfoDepth * std::sin (lfoPhase_);
        const float rHz = ringHz * (1.0f + lfo);
        const float sHz = shiftHz * (1.0f + lfo);

        const float ring = x * std::cos (ringPhase_) * sqrt2;
        const float fs = qa * std::cos (shiftPhase_) + qb * std::sin (shiftPhase_);
        out[i] = (1.0f - m) * ring + m * fs;

        ringPhase_ += kTwoPi * rHz / sr;
        if (ringPhase_ > kTwoPi) ringPhase_ -= kTwoPi;
        else if (ringPhase_ < -kTwoPi) ringPhase_ += kTwoPi;

        shiftPhase_ += kTwoPi * sHz / sr;
        if (shiftPhase_ > kTwoPi) shiftPhase_ -= kTwoPi;
        else if (shiftPhase_ < -kTwoPi) shiftPhase_ += kTwoPi;

        lfoPhase_ += kTwoPi * lfoHz / sr;
        if (lfoPhase_ > kTwoPi) lfoPhase_ -= kTwoPi;
    }
}
} // namespace gk
