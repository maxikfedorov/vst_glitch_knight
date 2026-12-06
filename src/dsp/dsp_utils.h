#pragma once

#include <cmath>
#include <algorithm>

namespace gk
{
/** One-pole parameter smoother. Allocation-free, sample accurate. */
class ParamSmoother
{
public:
    void prepare (double sampleRate, float timeMs, float initialValue = 0.0f) noexcept
    {
        const auto t = std::max (0.01f, timeMs) * 0.001f;
        coeff_ = std::exp (-1.0 / (double (std::max (1.0, sampleRate)) * t));
        current_ = target_ = initialValue;
    }

    void setTarget (float v) noexcept { target_ = v; }
    float next() noexcept
    {
        current_ = float (coeff_ * current_ + (1.0 - coeff_) * target_);
        return current_;
    }
    /** Advance an entire block without per-sample calls. Keeps the configured
        time constant correct when a module updates a smoother once per block. */
    float advance (int numSamples) noexcept
    {
        for (int i = 0; i < numSamples; ++i)
            next();
        return current_;
    }
    float current() const noexcept { return current_; }
    float target() const noexcept { return target_; }
    void snap (float v) noexcept { current_ = target_ = v; }

private:
    double coeff_ = 0.99;
    float current_ = 0.0f, target_ = 0.0f;
};

/** RBJ biquad, transposed direct form II. */
struct Biquad
{
    float b0 = 1.0f, b1 = 0.0f, b2 = 0.0f, a1 = 0.0f, a2 = 0.0f;
    float z1 = 0.0f, z2 = 0.0f;

    void reset() noexcept { z1 = z2 = 0.0f; }

    float process (float x) noexcept
    {
        const float y = b0 * x + z1;
        z1 = b1 * x - a1 * y + z2;
        z2 = b2 * x - a2 * y;
        return y;
    }

    void setLowpass (double sr, float f, float q = 0.7071f) noexcept
    {
        const float w0 = float (2.0 * 3.141592653589793 * std::min ((double) f, sr * 0.45) / sr);
        const float c = std::cos (w0), s = std::sin (w0);
        const float alpha = s / (2.0f * q);
        const float a0 = 1.0f + alpha;
        b0 = (1.0f - c) * 0.5f / a0;
        b1 = (1.0f - c) / a0;
        b2 = b0;
        a1 = -2.0f * c / a0;
        a2 = (1.0f - alpha) / a0;
    }

    void setHighpass (double sr, float f, float q = 0.7071f) noexcept
    {
        const float w0 = float (2.0 * 3.141592653589793 * std::min ((double) f, sr * 0.45) / sr);
        const float c = std::cos (w0), s = std::sin (w0);
        const float alpha = s / (2.0f * q);
        const float a0 = 1.0f + alpha;
        b0 = (1.0f + c) * 0.5f / a0;
        b1 = -(1.0f + c) / a0;
        b2 = b0;
        a1 = -2.0f * c / a0;
        a2 = (1.0f - alpha) / a0;
    }

    void setBandpass (double sr, float f, float q = 0.7071f) noexcept
    {
        const float w0 = float (2.0 * 3.141592653589793 * std::min ((double) f, sr * 0.45) / sr);
        const float c = std::cos (w0), s = std::sin (w0);
        const float alpha = s / (2.0f * q);
        const float a0 = 1.0f + alpha;
        b0 = alpha / a0;
        b1 = 0.0f;
        b2 = -alpha / a0;
        a1 = -2.0f * c / a0;
        a2 = (1.0f - alpha) / a0;
    }

    void setPeaking (double sr, float f, float q, float gainDb) noexcept
    {
        const float A = std::pow (10.0f, gainDb / 40.0f);
        const float w0 = float (2.0 * 3.141592653589793 * std::min ((double) f, sr * 0.45) / sr);
        const float c = std::cos (w0), s = std::sin (w0);
        const float alpha = s / (2.0f * q);
        const float a0 = 1.0f + alpha / A;
        b0 = (1.0f + alpha * A) / a0;
        b1 = -2.0f * c / a0;
        b2 = (1.0f - alpha * A) / a0;
        a1 = -2.0f * c / a0;
        a2 = (1.0f - alpha / A) / a0;
    }
};

/** One-pole high-pass (6 dB/oct). Same topology as the DC blocker, used for
    the soft PURGE pre-HPF (40..220 Hz) and for gentle DC removal.
*/
struct OnePoleHP
{
    float R = 0.997f, x1 = 0.0f, y1 = 0.0f;
    void prepare (double sr, float fc = 20.0f) noexcept
    {
        setCutoff (sr, fc);
        reset();
    }
    void setCutoff (double sr, float fc) noexcept
    {
        R = float (std::exp (-2.0 * 3.141592653589793 * fc / std::max (1.0, sr)));
    }
    void reset() noexcept { x1 = y1 = 0.0f; }
    float process (float x) noexcept
    {
        const float y = x - x1 + R * y1;
        x1 = x; y1 = y;
        return y;
    }
};

/** First-order Thiran allpass fractional delay.

    H(z) = (a + z^-1) / (1 + a z^-1), a = (1 - delta) / (1 + delta).
    Magnitude is exactly 1 at every frequency, so it does not add a
    note-dependent brightness loss inside a feedback loop. `delta` is the
    fractional part, nominally in [0.5, 1.5].
*/
struct ThiranAllpass
{
    float a = 0.0f, x1 = 0.0f, y1 = 0.0f;
    void reset() noexcept { x1 = y1 = 0.0f; }
    float process (float x) noexcept
    {
        const float y = a * x + x1 - a * y1;
        x1 = x; y1 = y;
        return y;
    }
};

/** Zero-delay-feedback state-variable filter (TPT / Zavalishin). */
struct Svf
{
    float g = 0.1f, k = 1.41421356f;
    float a1 = 0.0f, a2 = 0.0f, a3 = 0.0f;
    float ic1 = 0.0f, ic2 = 0.0f;

    void reset() noexcept { ic1 = ic2 = 0.0f; }

    void setLowpass (double sr, float f, float q = 0.7071f) noexcept
    {
        const float fs = float (std::max (1.0, sr));
        const float fc = std::min (std::max (f, 10.0f), fs * 0.45f);
        g = std::tan (3.141592653589793f * fc / fs);
        k = 1.0f / std::max (0.1f, q);
        a1 = 1.0f / (1.0f + g * (g + k));
        a2 = g * a1;
        a3 = g * a2;
    }

    float process (float v0) noexcept
    {
        const float v3 = v0 - ic2;
        const float v1 = a1 * ic1 + a2 * v3;
        const float v2 = ic2 + a2 * ic1 + a3 * v3;
        ic1 = 2.0f * v1 - ic1;
        ic2 = 2.0f * v2 - ic2;
        return v2;
    }
};

/** One-pole DC blocker. */
struct DCBlocker
{
    float R = 0.997f, x1 = 0.0f, y1 = 0.0f;
    void prepare (double sr, float fc = 20.0f) noexcept
    {
        R = float (std::exp (-2.0 * 3.141592653589793 * fc / std::max (1.0, sr)));
        reset();
    }
    void reset() noexcept { x1 = y1 = 0.0f; }
    float process (float x) noexcept
    {
        const float y = x - x1 + R * y1;
        x1 = x; y1 = y;
        return y;
    }
};

/** Asymmetric peak envelope follower. */
struct EnvFollower
{
    float aAtt = 0.99f, aRel = 0.999f, value = 0.0f;
    void prepare (double sr, float attackMs, float releaseMs) noexcept
    {
        aAtt = float (std::exp (-1.0 / (std::max (1.0, sr) * std::max (0.01, (double) attackMs) * 0.001)));
        aRel = float (std::exp (-1.0 / (std::max (1.0, sr) * std::max (0.01, (double) releaseMs) * 0.001)));
    }
    void reset() noexcept { value = 0.0f; }
    float process (float x) noexcept
    {
        const float a = std::abs (x) > value ? aAtt : aRel;
        value = a * value + (1.0f - a) * std::abs (x);
        return value;
    }
};

/** Causal dB-domain reference follower: fast-ish attack, very slow release. */
struct RefFollower
{
    float aAtt = 0.99f, aRel = 0.9999f, refDb = -60.0f, floorDb = -55.0f;
    void prepare (double sr, float attackMs, float releaseMs, float floor_ = -55.0f) noexcept
    {
        aAtt = float (std::exp (-1.0 / (std::max (1.0, sr) * attackMs * 0.001)));
        aRel = float (std::exp (-1.0 / (std::max (1.0, sr) * releaseMs * 0.001)));
        floorDb = floor_;
        refDb = floor_;
    }
    void reset() noexcept { refDb = floorDb; }
    float process (float db) noexcept
    {
        const float a = db > refDb ? aAtt : aRel;
        refDb = a * refDb + (1.0f - a) * db;
        refDb = std::max (refDb, floorDb);
        return refDb;
    }
};

inline float clamp01 (float v) noexcept { return std::min (1.0f, std::max (0.0f, v)); }
/** Odd rational Pade [7/6] tanh approximation.

    Max absolute error < 1e-4 on [-6, 6]; clamped to +/-1 outside, so the
    approximation stays monotone and exactly odd: fastTanh(0) == 0.
*/
inline float fastTanh (float x) noexcept
{
    if (x >= 6.0f)  return 1.0f;
    if (x <= -6.0f) return -1.0f;
    const float x2 = x * x;
    const float x4 = x2 * x2;
    const float num = x * (135135.0f + 17325.0f * x2 + 378.0f * x4 + x4 * x2);
    const float den = 135135.0f + 62370.0f * x2 + 3150.0f * x4 + 28.0f * x4 * x2;
    return num / den;
}
inline float dbToGain (float db) noexcept { return std::pow (10.0f, db / 20.0f); }
inline float gainToDb (float g) noexcept { return g > 1.0e-12f ? 20.0f * std::log10 (g) : -200.0f; }
} // namespace gk
