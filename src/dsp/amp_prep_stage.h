#pragma once

#include <memory>
#include <juce_dsp/juce_dsp.h>
#include "parameter_snapshot.h"
#include "dsp_utils.h"

namespace gk
{
/** Stage 3: Pre-Sat (2x) -> PURGE EQ -> Transient Pick-Tap. */
class AmpPrepStage
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (float* wet, const float* clean, const float* strike,
                  int numSamples, const ParameterSnapshot& p) noexcept;

private:
    double sr_ = 44100.0;
    std::unique_ptr<juce::dsp::Oversampling<float>> oversampler_;
    DCBlocker preDc_;
    Biquad hpf_, lpf_, mid_, pickHpf_;
    ParamSmoother driveS_, purgeS_, hpfS_, lpfS_, midFreqS_, midGainS_, pickS_;
    float bias_ = 0.0f;
    float biasCoeff_ = 0.99f;
    int lastDriveShape_ = -1;
    juce::AudioBuffer<float> osScratch_;
};
} // namespace gk
