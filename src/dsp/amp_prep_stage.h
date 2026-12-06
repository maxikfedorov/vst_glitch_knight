#pragma once

#include <memory>
#include <juce_dsp/juce_dsp.h>
#include "parameter_snapshot.h"
#include "dsp_utils.h"

namespace gk
{
/** Stage 3: Pre-Sat (2x, phase-matched dry/wet) -> PURGE EQ -> in-line Pick-Tap.

    The pre-saturation dry/wet blend is performed inside the oversampled
    domain, so the 0..5% drive ramp no longer comb-filters against the
    half-band IIR up/down path. The global SYS_MIX dry branch is aligned by a
    second identical oversampler instance (see alignDry()).
*/
class AmpPrepStage
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (float* wet, const float* clean, const float* strike,
                  int numSamples, const ParameterSnapshot& p) noexcept;

    /** Run the dry block through an identical half-band IIR oversampler so
        the engine's SYS_MIX dry branch has the same phase as the wet path. */
    void alignDry (float* left, float* right, int numSamples) noexcept;

    /** True when the wet path actually ran the 2x pre-saturation stage. */
    bool isPreSatActive() const noexcept { return preSatActive_; }

private:
    double sr_ = 44100.0;
    std::unique_ptr<juce::dsp::Oversampling<float>> oversampler_;
    std::unique_ptr<juce::dsp::Oversampling<float>> aligner_;
    DCBlocker preDc_;
    OnePoleHP hpf6_;
    Biquad lpf_, mid_;

    // In-line dynamic peaking "Pick-Tap": x + (10^(G/20) - 1) * BP(x).
    Biquad pickBp_;

    ParamSmoother driveS_, purgeS_, hpfS_, lpfS_, midFreqS_, midGainS_, pickS_;
    float bias_ = 0.0f;
    float biasCoeff_ = 0.99f;
    juce::AudioBuffer<float> osScratch_;
    bool preSatActive_ = false;
};
} // namespace gk
