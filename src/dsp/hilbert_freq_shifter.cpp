#include "hilbert_freq_shifter.h"
#include "dsp_utils.h"

#include <cmath>

namespace gk
{
namespace
{
// 4+4 Niemitalo (z^-2) pole set, verified over 44.1/48/96 kHz.
constexpr float kChainA4[4] = {
    0.6923878f, 0.9360654322959f, 0.9882295226860f, 0.9987488452737f
};
constexpr float kChainB4[4] = {
    0.4021921162426f, 0.8561710882420f, 0.9722909545651f, 0.9952884791278f
};
// 6+6 set numerically optimised for 192 kHz (max phase error ~0.28 deg
// over 25 Hz .. 20 kHz).
constexpr float kChainA6[6] = {
    0.643052631465f, 0.890421748814f, 0.970628392501f,
    0.992437303203f, 0.997996751390f, 0.999725428803f
};
constexpr float kChainB6[6] = {
    0.381801617433f, 0.799063168814f, 0.942372403396f,
    0.985201478458f, 0.996082295592f, 0.999059673095f
};
constexpr float kTwoPi = 6.283185307179586f;
} // namespace

void HilbertFreqShifter::prepare (double sampleRate, int) noexcept
{
    sr_ = sampleRate > 0.0 ? sampleRate : 44100.0;
    sections_ = sr_ >= 176400.0 ? 6 : 4;
    for (int k = 0; k < sections_; ++k)
    {
        const float a1 = sections_ == 6 ? kChainA6[k] : kChainA4[k];
        const float a2 = sections_ == 6 ? kChainB6[k] : kChainB4[k];
        chainA_[k].a2 = a1 * a1;
        chainB_[k].a2 = a2 * a2;
    }
    reset();
}

void HilbertFreqShifter::reset() noexcept
{
    for (int k = 0; k < kMaxSections; ++k)
    {
        chainA_[k].reset();
        chainB_[k].reset();
    }
    h1Delay_ = 0.0f;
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

        // H1 = z^-1 * A1(z^2); H2 = A2(z^2).
        float qa = h1Delay_;
        h1Delay_ = x;
        for (int k = 0; k < sections_; ++k) qa = chainA_[k].process (qa);
        float qb = x;
        for (int k = 0; k < sections_; ++k) qb = chainB_[k].process (qb);

        const float lfo = lfoDepth * std::sin (lfoPhase_);
        const float rHz = ringHz * (1.0f + lfo);
        const float sHz = shiftHz * (1.0f + lfo);

        // Ring modulator uses the phase-coherent quadrature signal H2(x).
        const float ring = qb * std::cos (ringPhase_) * sqrt2;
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
