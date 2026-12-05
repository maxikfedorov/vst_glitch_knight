#pragma once

#include "dsp_utils.h"

namespace gk
{
/** Musical bit-depth + fractional sample-rate crusher.

    Sharp mode: PolyBLEP-smoothed sample-and-hold steps (CYBER / SHARD).
    Smooth mode: quadratic Bezier reconstruction between held samples (VEIL).
    Both modes use a clock micro-jitter and a 2-pole SVF reconstruction LPF
    whose cutoff tracks the decimation rate (Decimort "Images" filter).
*/
class BitCrusher
{
public:
    void prepare (double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void process (const float* in, float* out, int numSamples,
                  float bitDepth, float srReduce, float mix,
                  bool smooth = false, float chaos = 0.0f) noexcept;

private:
    float nextRand() noexcept;

    double sr_ = 44100.0;
    float phase_ = 0.0f;
    float held_ = 0.0f;
    float prev_ = 0.0f;
    float pendingStep_ = 0.0f;
    float bits_ = 16.0f;
    float red_ = 1.0f;

    Svf recon_;
    float reconHz_ = -1.0f;
    int reconCounter_ = 0;

    uint32_t rng_ = 0x9E3779B9u;
};
} // namespace gk
