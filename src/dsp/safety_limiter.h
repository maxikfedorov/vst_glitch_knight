#pragma once

namespace gk
{
/** Smooth soft limiter: knee 0.80, ceiling -0.1 dBFS. Stateless per sample. */
class SafetyLimiter
{
public:
    void prepare (double sampleRate) noexcept;
    void reset() noexcept {}
    void process (float* buffer, int numSamples) noexcept;

    float getLastPeak() const noexcept { return lastPeak_; }

private:
    float knee_ = 0.80f;
    float ceiling_ = 0.98855f;
    float lastPeak_ = 0.0f;
};
} // namespace gk
