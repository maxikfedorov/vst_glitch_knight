#include "temporal_core.h"

#include <cmath>

namespace gk
{
void TemporalCore::prepare (double sampleRate, int) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    ringSize_ = 1;
    const int need = int (std::ceil (sr_ * 2.0)) + 16;
    while (ringSize_ < need) ringSize_ <<= 1;

    history_.assign ((size_t) ringSize_, 0.0f);
    loop_.assign ((size_t) ringSize_, 0.0f);
    fbBuf_.assign ((size_t) ringSize_, 0.0f);

    cleaveS_.prepare (sr_, 60.0f, 60.0f);
    decayS_.prepare (sr_, 40.0f, 0.4f);
    xfadeS_.prepare (sr_, 60.0f, 3.0f);
    centsS_.prepare (sr_, 60.0f, 0.0f);
    duckS_.prepare (sr_, 15.0f, 0.5f);
    fbS_.prepare (sr_, 15.0f, 0.0f);

    fbDc_.prepare (sr_, 10.0f);
    const float a = float (std::exp (-2.0 * 3.141592653589793 * 3000.0 / sr_));
    fbLp_ = 0.0f;
    (void) a;
    reset();
}

void TemporalCore::reset() noexcept
{
    std::fill (history_.begin(), history_.end(), 0.0f);
    std::fill (loop_.begin(), loop_.end(), 0.0f);
    std::fill (fbBuf_.begin(), fbBuf_.end(), 0.0f);
    writePos_ = 0;
    fbWrite_ = 0;
    loopLen_ = 64;
    engaged_ = releasing_ = latched_ = prevSiege_ = false;
    siegeGain_ = 0.0f;
    heldTime_ = 0.0f;
    headA_ = headB_ = grainT_ = 0.0f;
    grainActive_ = false;
    fbDc_.reset();
    fbLp_ = 0.0f;
}

float TemporalCore::nextRand() noexcept
{
    rng_ ^= rng_ << 13; rng_ ^= rng_ >> 17; rng_ ^= rng_ << 5;
    return float (rng_ & 0x00FFFFFFu) / float (0x01000000u);
}

int TemporalCore::computeLoopLength (float cleaveMs, int div, bool bpmSync, double bpm) const noexcept
{
    double ms = cleaveMs;
    if (bpmSync)
    {
        static const double mult[] = { 0.0625, 0.125, 1.0 / 12.0, 0.25, 1.0 / 6.0, 0.5, 1.0 };
        const int idx = std::min (6, std::max (0, div));
        const double b = bpm > 1.0 ? bpm : 120.0;
        ms = (60000.0 / b) * mult[idx];
    }
    ms = std::min (1000.0, std::max (5.0, ms));
    int len = int (std::lround (ms * 0.001 * sr_));
    return std::min (ringSize_ / 2, std::max (64, len));
}

void TemporalCore::capture (float cleaveMs, int div, bool bpmSync, double bpm,
                            bool zcSnap) noexcept
{
    loopLen_ = computeLoopLength (cleaveMs, div, bpmSync, bpm);
    int start = (writePos_ - loopLen_ + ringSize_) % ringSize_;

    if (zcSnap)
    {
        const int radius = std::max (1, int (0.001 * sr_));
        int best = start;
        float bestAbs = 1.0e9f;
        for (int k = -radius; k <= radius; ++k)
        {
            const int idx = (start + k + ringSize_) % ringSize_;
            const float a = std::abs (history_[(size_t) idx]);
            if (a < bestAbs) { bestAbs = a; best = idx; }
        }
        start = best;
    }

    for (int j = 0; j < loopLen_; ++j)
        loop_[(size_t) j] = history_[(size_t) ((start + j) % ringSize_)];

    headA_ = 0.0f;
    headB_ = 0.0f;
    grainT_ = 0.0f;
    grainActive_ = false;
    heldTime_ = 0.0f;
    prevOut_ = 0.0f;
    maxSeamJump_ = 0.0f;
    seamCount_ = 0;
    skipSeam_ = int (xfade_) + 8;
    fbDc_.reset();
    fbLp_ = 0.0f;
    xfade_ = xfadeS_.current();
}

float TemporalCore::wrapPos (float pos) const noexcept
{
    const float span = float (std::max (1, loopLen_ - int (xfade_)));
    if (pos >= loopLen_) pos -= span;
    else if (pos < 0.0f) pos += span;
    return pos;
}

float TemporalCore::readRaw (float pos) const noexcept
{
    const int n = loopLen_;
    const int i = int (std::floor (pos));
    const float f = pos - float (i);
    const float p0 = loop_[(size_t) ((i - 1 + n) % n)];
    const float p1 = loop_[(size_t) ((i + n) % n)];
    const float p2 = loop_[(size_t) ((i + 1) % n)];
    const float p3 = loop_[(size_t) ((i + 2) % n)];
    const float c0 = -f * (f - 1.0f) * (f - 2.0f) / 6.0f;
    const float c1 = (f + 1.0f) * (f - 1.0f) * (f - 2.0f) / 2.0f;
    const float c2 = -(f + 1.0f) * f * (f - 2.0f) / 2.0f;
    const float c3 = (f + 1.0f) * f * (f - 1.0f) / 6.0f;
    return c0 * p0 + c1 * p1 + c2 * p2 + c3 * p3;
}

float TemporalCore::readHead (float pos) const noexcept
{
    float a = readRaw (pos);
    if (xfade_ > 0.5f && pos >= float (loopLen_) - xfade_)
    {
        const float h = (pos - (float (loopLen_) - xfade_)) / xfade_;
        const float hann = 0.5f - 0.5f * std::cos (3.141592653589793f * h);
        const float b = readRaw (pos - (float (loopLen_) - xfade_));
        a = (1.0f - hann) * a + hann * b;
    }
    return a;
}

void TemporalCore::process (const float* in, float* out, int numSamples,
                            const ParameterSnapshot& p, const float* envelope,
                            double bpm) noexcept
{
    cleaveS_.setTarget (p.core_cleave_ms);
    decayS_.setTarget (p.core_decay);
    xfadeS_.setTarget (p.adv_xfade_ms);
    centsS_.setTarget (p.adv_drift_cents);
    duckS_.setTarget (p.adv_thru_duck / 100.0f);
    fbS_.setTarget (p.adv_temporal_fb / 100.0f);
    xfade_ = xfadeS_.next();
    const float cleaveNow = cleaveS_.next();

    bool target;
    if (p.adv_siege_latch)
    {
        if (p.core_siege && !prevSiege_) latched_ = !latched_;
        target = latched_;
    }
    else
    {
        target = p.core_siege;
    }
    prevSiege_ = p.core_siege;

    if (target && !engaged_)
    {
        capture (cleaveNow, p.adv_cleave_div, p.adv_bpm_sync, bpm,
                 p.adv_zc_snap);
        engaged_ = true;
        releasing_ = false;
        siegeGain_ = 0.0f;
    }
    if (!target && engaged_)
        releasing_ = true;

    const float fadeStep = float (1.0 / (0.004 * sr_));
    const int drift = std::min (3, std::max (0, p.adv_drift_shape));
    const float d = clamp01 (decayS_.next());
    const float tau = std::max (0.2f, 2.2f - 1.85f * d);
    const float cents = std::pow (2.0f, centsS_.next() / 1200.0f);
    const float duck = clamp01 (duckS_.next());
    const float fb = std::min (0.96f, std::max (0.0f, fbS_.next()));
    const float dampCoeff = float (std::exp (-2.0 * 3.141592653589793 * 3000.0 / sr_));
    const int grainLen = std::max (1, int (0.0025 * sr_));
    maxSeamJump_ = 0.0f;
    seamCount_ = 0;

    for (int i = 0; i < numSamples; ++i)
    {
        const float x = in[i];
        history_[(size_t) writePos_] = x;
        writePos_ = (writePos_ + 1) % ringSize_;

        if (target) siegeGain_ = std::min (1.0f, siegeGain_ + fadeStep);
        else        siegeGain_ = std::max (0.0f, siegeGain_ - fadeStep);
        if (engaged_ && !target && siegeGain_ <= 0.0f)
        {
            engaged_ = false;
            releasing_ = false;
        }

        float wet = x;   // wet path passes dry when SIEGE is inactive
        bool wrapped = false;
        if (engaged_ && loopLen_ > 0)
        {
            float speed;
            if (drift == 0)
                speed = 1.0f - 0.96f * d * (1.0f - std::exp (-heldTime_ / tau));
            else if (drift == 1)
                speed = 1.0f + 1.0f * d * (1.0f - std::exp (-heldTime_ / tau));
            else if (drift == 3)
                speed = -(1.0f - 0.90f * d * (1.0f - std::exp (-heldTime_ / tau)));
            else
                speed = 1.0f;
            speed *= cents;

            const float beforeA = headA_;
            headA_ = wrapPos (headA_ + speed);
            if (headA_ < beforeA - 0.5f) wrapped = true;
            if (drift == 2)
            {
                if (grainActive_)
                {
                    const float beforeB = headB_;
                    headB_ = wrapPos (headB_ + speed);
                    if (headB_ < beforeB - 0.5f) wrapped = true;
                    grainT_ += 1.0f / float (grainLen);
                    if (grainT_ >= 1.0f)
                    {
                        grainT_ = 0.0f;
                        grainActive_ = false;
                        headA_ = headB_;
                    }
                }
                else if (d > 0.01f)
                {
                    // deterministic jump at each wrap, scaled by CORE_DECAY
                    if (headA_ < 1.0f)
                    {
                        const float off = (nextRand() * 2.0f - 1.0f) * 0.25f
                                          * d * float (loopLen_);
                        headB_ = wrapPos (headA_ + off);
                        grainT_ = 0.0f;
                        grainActive_ = true;
                    }
                }
            }

            float a = readHead (headA_);
            if (drift == 3 && xfade_ > 0.5f && headA_ < xfade_)
            {
                const float span = float (std::max (1, loopLen_ - int (xfade_)));
                const float h = headA_ / xfade_;
                const float hann = 0.5f - 0.5f * std::cos (3.141592653589793f * h);
                const float b = readRaw (headA_ + span);
                a = (1.0f - hann) * b + hann * a;
            }
            if (grainActive_)
            {
                const float b = readHead (headB_);
                const float hann = 0.5f - 0.5f * std::cos (3.141592653589793f * grainT_);
                wet = (1.0f - hann) * a + hann * b;
            }
            else
            {
                wet = a;
            }

            // honest loop-length feedback
            const int fbRead = (fbWrite_ - loopLen_ + ringSize_) % ringSize_;
            const float fbSig = fbBuf_[(size_t) fbRead];
            const float dc = fbDc_.process (fbSig);
            fbLp_ = dampCoeff * fbLp_ + (1.0f - dampCoeff) * dc;
            wet += fb * std::tanh (fbLp_);
            fbBuf_[(size_t) fbWrite_] = wet;
            fbWrite_ = (fbWrite_ + 1) % ringSize_;

            wet = wet * (1.0f - duck * envelope[i]) + x * duck;
            heldTime_ += 1.0f / float (sr_);
        }

        // Crossfade dry <-> loop on capture/release (3-5 ms).
        const float outVal = x + siegeGain_ * (wet - x);
        if (engaged_ && wrapped && skipSeam_ == 0)
        {
            maxSeamJump_ = std::max (maxSeamJump_, std::abs (outVal - prevOut_));
            ++seamCount_;
        }
        if (skipSeam_ > 0) --skipSeam_;
        prevOut_ = outVal;
        out[i] = outVal;
    }
}
} // namespace gk
