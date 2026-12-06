#pragma once

#include <atomic>
#include <vector>
#include <juce_audio_basics/juce_audio_basics.h>

#include "parameter_snapshot.h"
#include "input_stage.h"
#include "di_brain.h"
#include "temporal_core.h"
#include "amp_prep_stage.h"
#include "harmonic_mutator.h"
#include "stereo_spreader.h"
#include "safety_limiter.h"

namespace gk
{
/** Iteration 3B DSP engine.

    Wet path is mono (L+R)*0.5; dry path stays stereo. Bypass is bit-exact.
    Stage 2 is inserted between Temporal and Amp-Prep. To make
    ADV_SIGNAL_ORDER click-free the engine keeps two independent stateful
    paths (Temporal->Mutator and Mutator->Temporal); the inactive path is
    asleep until an order change, then it is warmed for 18 ms and crossfaded
    over 20 ms. All buffers are allocated in prepare().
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
    int   getActiveMode() const noexcept { return activeMode_.load (std::memory_order_relaxed); }
    int   getLastMidiNote() const noexcept { return lastMidiNote_.load (std::memory_order_relaxed); }
    bool  getHaveMidiNote() const noexcept { return haveMidiNoteAtomic_.load (std::memory_order_relaxed); }
    float getPitchBendSemis() const noexcept { return pitchBendSemis_.load (std::memory_order_relaxed); }
    float getVeilDropoutFraction() const noexcept { return veilDropoutFrac_.load (std::memory_order_relaxed); }
    float getPitchConfidence() const noexcept { return pitchConfidence_.load (std::memory_order_relaxed); }
    float getPitchPeriodMs() const noexcept { return pitchPeriodMs_.load (std::memory_order_relaxed); }
    float getPitchLatencyMs() const noexcept { return pitchLatencyMs_.load (std::memory_order_relaxed); }
    bool  isOrderSwitching() const noexcept { return orderPhase_ != OrderPhase::Idle; }
    bool  isHibernating() const noexcept { return hibernating_.load (std::memory_order_relaxed); }
    long long getHibernatedFrames() const noexcept { return hibernatedFrames_.load (std::memory_order_relaxed); }
    int   getHibernationWakes() const noexcept { return hibernationWakes_.load (std::memory_order_relaxed); }
    void  setHibernationEnabled (bool on) noexcept { hibernationEnabled_.store (on, std::memory_order_relaxed); }

    /** Message-thread helper used by gk_ui_snapshot for deterministic pixels. */
    void setTelemetryForSnapshot (float strike, float tail, float env,
                                  int midiNote = -1, bool haveNote = false) noexcept;

private:
    enum class OrderPhase { Idle, Warm, Fade };

    void processSegment (const float* const* input, float* const* output,
                         int numChannels, int start, int numSamples,
                         const ParameterSnapshot& p, double bpm,
                         float& strikeMax, float& tailMax, float& envMax) noexcept;
    void processPath (int path, const float* in, float* out, int numSamples,
                      const ParameterSnapshot& p,
                      const MutatorMidiState& midi, double bpm) noexcept;
    void handleMidi (const juce::MidiMessage& msg, const ParameterSnapshot& p) noexcept;
    void resetPath (int path, int mode) noexcept;
    void flushDspStates() noexcept;

    double sampleRate_ = 44100.0;
    int maxBlockSize_ = 512;

    InputStage input_;
    DiBrain brain_;
    TemporalCore temporalA_, temporalB_;
    HarmonicMutator mutatorA_, mutatorB_;
    AmpPrepStage ampPrep_;
    StereoSpreader spreader_;
    SafetyLimiter limiter_;

    std::vector<float> mono_, clean_, strike_, tail_, env_, instDepth_;
    std::vector<float> pathA_, pathB_, tempBuf_, wetFinal_, wetL_, wetR_;
    std::vector<float> dryL_, dryR_;
    ParamSmoother mixS_, outS_;
    float engageGain_ = 0.0f;
    float instGain_ = 0.0f;

    int activePath_ = 0, targetPath_ = 0;
    OrderPhase orderPhase_ = OrderPhase::Idle;
    int orderCounter_ = 0;
    int warmSamples_ = 794;
    int fadeSamples_ = 882;

    int midiNote_ = -1;
    bool haveMidiNote_ = false;
    int lastMidiNoteValue_ = -1;
    float pitchBendNorm_ = 0.0f;

    alignas(64) std::atomic<float> inPeakDb_ { -200.0f };
    alignas(64) std::atomic<float> outPeakDb_ { -200.0f };
    alignas(64) std::atomic<float> rmsDb_ { -200.0f };
    alignas(64) std::atomic<float> brainStrike_ { 0.0f };
    alignas(64) std::atomic<float> brainTail_ { 0.0f };
    alignas(64) std::atomic<float> brainEnv_ { 0.0f };
    alignas(64) std::atomic<bool>  siegeActive_ { false };
    alignas(64) std::atomic<bool>  engaged_ { true };
    alignas(64) std::atomic<bool>  inClip_ { false };
    alignas(64) std::atomic<float> seamJump_ { 0.0f };
    alignas(64) std::atomic<int>   seamCount_ { 0 };
    alignas(64) std::atomic<int>   channels_ { 0 };
    alignas(64) std::atomic<int>   activeMode_ { 0 };
    alignas(64) std::atomic<int>   lastMidiNote_ { -1 };
    alignas(64) std::atomic<bool>  haveMidiNoteAtomic_ { false };
    std::atomic<float> pitchBendSemis_ { 0.0f };
    std::atomic<float> veilDropoutFrac_ { 0.0f };
    std::atomic<float> pitchConfidence_ { 0.0f };
    std::atomic<float> pitchPeriodMs_ { 0.0f };
    std::atomic<float> pitchLatencyMs_ { 0.0f };

    double idleSeconds_ = 0.0;
    std::atomic<bool> hibernating_ { false };
    std::atomic<bool> hibernationEnabled_ { true };
    std::atomic<long long> hibernatedFrames_ { 0 };
    std::atomic<int> hibernationWakes_ { 0 };
};
} // namespace gk
