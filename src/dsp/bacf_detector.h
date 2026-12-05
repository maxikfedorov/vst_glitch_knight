#pragma once

// Lightweight 1-bit autocorrelation (BACF, Cycfi-style) used by the pitch
// shifter (pitch-synchronous head spacing) and by the SIEGE freeze
// (pitch-locked short loop).
//
// The sign history is a packed bitset and the lag search uses
// std::popcount on 64-bit XOR words. A short float history is kept only for
// sub-sample refinement of the chosen period. Allocation-free at runtime.

#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>

namespace gk
{
class BacfDetector
{
public:
    static constexpr int kHistory = 16384;    // sign samples (power of two)
    static constexpr int kBits = kHistory / 64;
    static constexpr int kWindow = 512;       // bits compared per lag
    static constexpr int kCoarseWindow = 512;
    static constexpr int kUpdatePeriod = 2048;

    void prepare (double sampleRate) noexcept
    {
        sr_ = sampleRate > 0.0 ? sampleRate : 44100.0;
        minLag_ = std::max (2, int (std::lround (sr_ / 2500.0)));
        maxLag_ = std::min (kHistory / 2 - kWindow - 2,
                            std::max (minLag_ + 4, int (std::lround (sr_ / 30.0))));
        reset();
    }

    void reset() noexcept
    {
        bits_.fill (0);
        samples_.fill (0.0f);
        scratch_.fill (0);
        pos_ = 0;
        counter_ = 0;
        lag_ = 0.0f;
        confidence_ = 0.0f;
        valid_ = false;
    }

    void setEnabled (bool on) noexcept { enabled_ = on; }
    bool isEnabled() const noexcept { return enabled_; }

    void push (float x) noexcept
    {
        const int idx = pos_ & (kHistory - 1);
        const uint64_t mask = 1ull << (idx & 63);
        uint64_t& w = bits_[(size_t) (idx >> 6)];
        if (x >= 0.0f) w |= mask;
        else           w &= ~mask;
        samples_[(size_t) idx] = x;
        ++pos_;
        if (++counter_ >= kUpdatePeriod)
        {
            counter_ = 0;
            if (enabled_ && pos_ > maxLag_ + kWindow + 8)
                analyze();
        }
    }

    float getLagSamples() const noexcept { return lag_; }
    float getLagMs() const noexcept { return float (lag_ / sr_ * 1000.0); }
    float getConfidence() const noexcept { return confidence_; }
    bool  isValid() const noexcept { return valid_ && confidence_ > 0.55f; }

private:
    uint64_t scratchWord (int bitIndex) const noexcept
    {
        const int w = bitIndex >> 6;
        const int off = bitIndex & 63;
        uint64_t v = scratch_[(size_t) w] >> off;
        if (off != 0)
            v |= scratch_[(size_t) w + 1] << (64 - off);
        return v;
    }

    int distance (int aBit, int bBit, int nBits) const noexcept
    {
        int d = 0;
        const int words = nBits >> 6;
        for (int w = 0; w < words; ++w)
            d += std::popcount (scratchWord (aBit + w * 64)
                                ^ scratchWord (bBit + w * 64));
        const int rem = nBits & 63;
        if (rem != 0)
            d += std::popcount ((scratchWord (aBit + words * 64)
                                 ^ scratchWord (bBit + words * 64))
                                & ((1ull << rem) - 1ull));
        return d;
    }

    float correlationAt (int lag, int window) const noexcept
    {
        const int head = kWindow + maxLag_;
        const int a0 = head - window;
        const int b0 = head - window - lag;
        const int d = distance (a0, b0, window);
        return 1.0f - 2.0f * float (d) / float (window);
    }

    void fillScratch() noexcept
    {
        const int head = kWindow + maxLag_;
        const int words = (head + 63) / 64 + 1;
        const int start = pos_ - head;
        scratch_.fill (0);
        for (int j = 0; j < words; ++j)
        {
            int bit = start + j * 64;
            int w = bit >> 6;
            const int off = bit & 63;
            w %= kBits;
            if (w < 0) w += kBits;
            uint64_t v = bits_[(size_t) w] >> off;
            if (off != 0)
                v |= bits_[(size_t) ((w + 1) % kBits)] << (64 - off);
            scratch_[(size_t) j] = v;
        }
    }

    float floatCorrelation (float lag) const noexcept
    {
        const int L = int (std::lround (lag));
        const int W = 128;
        if (L <= 0 || L + W + 2 >= kHistory)
            return 0.0f;
        double ab = 0.0, aa = 0.0, bb = 0.0;
        const int mask = kHistory - 1;
        for (int i = 0; i < W; ++i)
        {
            const float a = samples_[(size_t) ((pos_ - 1 - i) & mask)];
            const float b = samples_[(size_t) ((pos_ - 1 - i - L) & mask)];
            ab += double (a) * double (b);
            aa += double (a) * double (a);
            bb += double (b) * double (b);
        }
        const double den = std::sqrt (aa * bb) + 1.0e-12;
        return float (ab / den);
    }

    float refineFloatLag (int baseLag) const noexcept
    {
        const int lo = std::max (minLag_, baseLag - 11);
        const int hi = std::min (maxLag_, baseLag + 11);
        float bestC = -2.0f;
        int bestL = baseLag;
        for (int L = lo; L <= hi; ++L)
        {
            const float c = floatCorrelation (float (L));
            if (c > bestC) { bestC = c; bestL = L; }
        }
        const float cm = floatCorrelation (float (std::max (minLag_, bestL - 1)));
        const float c0 = bestC;
        const float cp = floatCorrelation (float (std::min (maxLag_, bestL + 1)));
        float delta = 0.0f;
        const float den = cm - 2.0f * c0 + cp;
        if (std::abs (den) > 1.0e-6f)
            delta = 0.5f * (cm - cp) / den;
        delta = std::min (0.5f, std::max (-0.5f, delta));
        return float (bestL) + delta;
    }

    void analyze() noexcept
    {
        fillScratch();

        // Sign correlation table. The 1-bit correlation is flat near lag 0,
        // so use the first local maximum after a dip: the fundamental period.
        int count = 0;
        for (int lag = minLag_; lag <= maxLag_ && count < int (corr_.size());
             lag += 8)
        {
            corr_[(size_t) count] = correlationAt (lag, kCoarseWindow);
            ++count;
        }
        if (count < 3)
            return;

        bool seenDip = false;
        int baseLag = 0;
        float best = -1.0f;
        int bestLag = minLag_;
        for (int i = 0; i < count; ++i)
            if (corr_[(size_t) i] > best)
            {
                best = corr_[(size_t) i];
                bestLag = minLag_ + 8 * i;
            }
        for (int i = 1; i < count - 1; ++i)
        {
            if (corr_[(size_t) i] < 0.25f)
                seenDip = true;
            if (seenDip && corr_[(size_t) i] > corr_[(size_t) i - 1]
                && corr_[(size_t) i] >= corr_[(size_t) i + 1]
                && corr_[(size_t) i] > 0.55f)
            {
                baseLag = minLag_ + 8 * i;
                break;
            }
        }
        if (baseLag == 0)
            baseLag = bestLag;

        lag_ = refineFloatLag (baseLag);
        confidence_ = std::max (0.0f, std::min (1.0f, floatCorrelation (lag_)));
        valid_ = true;
    }

    double sr_ = 44100.0;
    int minLag_ = 18, maxLag_ = 1470;

    std::array<uint64_t, kBits> bits_ {};
    std::array<float, kHistory> samples_ {};
    std::array<uint64_t, 192> scratch_ {};
    std::array<float, 8192> corr_ {};

    int pos_ = 0;
    int counter_ = 0;
    float lag_ = 0.0f;
    float confidence_ = 0.0f;
    bool valid_ = false;
    bool enabled_ = true;
};
} // namespace gk
