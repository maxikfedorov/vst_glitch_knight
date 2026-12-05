#pragma once

#include <vector>
#include <cstdint>

#include "parameter_snapshot.h"
#include "pitch_shifter.h"
#include "hilbert_freq_shifter.h"
#include "comb_resonator.h"
#include "bit_crusher.h"

namespace gk
{
/** MIDI state passed from the engine to the mutator. */
struct MutatorMidiState
{
    int   note = -1;
    bool  haveNote = false;
    float bendSemis = 0.0f;
    bool  follow = false;
    int   noteMin = 24;
    int   noteMax = 96;
};

/** Stage 2 Harmonic Mutator: five archetypes and a clickless two-slot
    mode switch (18 ms warm-up + 20 ms linear complementary crossfade).
    All buffers are allocated in prepare(); process() is allocation-free.
*/
class HarmonicMutator
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;
    /** Snap the active slot to a mode without a mode crossfade. Used when the
        engine warms a whole signal-order path; the order crossfade already
        masks the change. */
    void setModeImmediate (int mode) noexcept;

    void process (const float* in, float* out, int numSamples,
                  const ParameterSnapshot& p, const MutatorMidiState& midi,
                  const float* instinctDepth) noexcept;

    int  getActiveMode() const noexcept { return slots_[active_].mode; }
    float getPitchConfidence() const noexcept { return slots_[active_].pitch.getConfidence(); }
    float getPitchPeriodMs() const noexcept { return slots_[active_].pitch.getDetectedPeriodMs(); }
    float getPitchLatencyMs() const noexcept { return slots_[active_].pitch.getLatencyMs(); }
    bool isSwitching() const noexcept { return phase_ != Phase::Idle; }
    /** Fraction of active-VEIL samples inside a dropout envelope (telemetry). */
    float getDropoutFraction() const noexcept
    {
        return veilSamplesTotal_ > 0
            ? float (veilDropoutTotal_) / float (veilSamplesTotal_) : 0.0f;
    }

private:
    enum class Phase { Idle, Warm, Fade };

    struct Slot
    {
        int mode = 0;
        PitchShifter pitch;
        HilbertFreqShifter cyber;
        CombResonator comb;
        BitCrusher crush;
        std::vector<float> a, b, delay;
        uint32_t rng = 0x12345678u;

        float packetCounter = 0.0f;
        float packetTarget = 0.0f;
        float packetDelay = 0.0f;

        float dropoutTimer = 0.0f;
        float dropoutLeft = 0.0f;
        float dropoutLength = 0.0f;
        float dropoutDepth = 0.0f;
        float dropoutPhase = 0.0f;

        void prepare (double sr, int maxBlock) noexcept;
        void reset (uint32_t seed) noexcept;
        float nextRand() noexcept;
    };

    void processSlot (Slot& slot, const float* in, float* out, int numSamples,
                      const ParameterSnapshot& p, const MutatorMidiState& midi) noexcept;

    double sr_ = 44100.0;
    Slot slots_[2];
    std::vector<float> bufA_, bufB_;
    int active_ = 0, target_ = 0;
    Phase phase_ = Phase::Idle;
    int switchCounter_ = 0;
    int warmSamples_ = 794;   // 18 ms @ 44.1 kHz
    int fadeSamples_ = 882;   // 20 ms @ 44.1 kHz
    long long veilDropoutTotal_ = 0;
    long long veilSamplesTotal_ = 0;
};
} // namespace gk
