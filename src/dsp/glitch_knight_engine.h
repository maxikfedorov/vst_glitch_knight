#pragma once

#include <atomic>
#include <vector>
#include <juce_audio_basics/juce_audio_basics.h>

#include "parameter_snapshot.h"
#include "input_stage.h"
#include "di_brain.h"
#include "temporal_core.h"
#include "amp_prep_stage.h"
#include "safety_limiter.h"

namespace gk
{
/** Iteration 2B DSP Foundation engine.
    Wet path is mono (L+R)*0.5; dry path stays stereo. Bypass is bit-exact.
*/
class GlitchKnightEngine
{
public:
    void prepare (double sampleRate, int maximumBlockSize) noexcept;
    void reset() noexcept;

    void processBlock (const float* const* input, float* const* output,
                       int numChannels, int numSamples,
                       const ParameterSnapshot& params,
                       double bpm = 120.0,
                       const juce::MidiBuffer* midi = nullptr) noexcept;

    float getPeakDb() const noexcept     { return outPeakDb_.load (std::memory_order_relaxed); }
    float getInPeakDb() const noexcept   { return inPeakDb_.load (std::memory_order_relaxed); }
    float getRmsDb() const noexcept      { return rmsDb_.load (std::memory_order_relaxed); }
    float getBrainStrike() const noexcept{ return brainStrike_.load (std::memory_order_relaxed); }
    float getBrainTail() const noexcept  { return brainTail_.load (std::memory_order_relaxed); }
    float getBrainEnv() const noexcept   { return brainEnv_.load (std::memory_order_relaxed); }
    bool  isSiegeActive() const noexcept { return siegeActive_.load (std::memory_order_relaxed); }
    bool  isEngaged() const noexcept     { return engaged_.load (std::memory_order_relaxed); }
    bool  getInputClip() const noexcept  { return inClip_.load (std::memory_order_relaxed); }
    float getSeamJump() const noexcept   { return seamJump_.load (std::memory_order_relaxed); }
    int   getSeamCount() const noexcept  { return seamCount_.load (std::memory_order_relaxed); }
    int   getChannels() const noexcept   { return channels_.load (std::memory_order_relaxed); }

private:
    double sampleRate_ = 44100.0;
    int maxBlockSize_ = 512;

    InputStage input_;
    DiBrain brain_;
    TemporalCore temporal_;
    AmpPrepStage ampPrep_;
    SafetyLimiter limiter_;

    std::vector<float> mono_, clean_, strike_, tail_, env_, wet_;
    ParamSmoother mixS_, outS_;
    float engageGain_ = 0.0f;
    float instGain_ = 0.0f;

    std::atomic<float> inPeakDb_ { -200.0f };
    std::atomic<float> outPeakDb_ { -200.0f };
    std::atomic<float> rmsDb_ { -200.0f };
    std::atomic<float> brainStrike_ { 0.0f };
    std::atomic<float> brainTail_ { 0.0f };
    std::atomic<float> brainEnv_ { 0.0f };
    std::atomic<bool>  siegeActive_ { false };
    std::atomic<bool>  engaged_ { true };
    std::atomic<bool>  inClip_ { false };
    std::atomic<float> seamJump_ { 0.0f };
    std::atomic<int>   seamCount_ { 0 };
    std::atomic<int>   channels_ { 0 };
};
} // namespace gk
