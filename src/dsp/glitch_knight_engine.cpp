#include "glitch_knight_engine.h"

#include <cmath>
#include <algorithm>

namespace gk
{
void GlitchKnightEngine::prepare (double sampleRate, int maximumBlockSize) noexcept
{
    sampleRate_ = sampleRate > 0.0 ? sampleRate : 44100.0;
    maxBlockSize_ = std::max (1, maximumBlockSize);

    const size_t n = (size_t) maxBlockSize_;
    mono_.assign (n, 0.0f);
    clean_.assign (n, 0.0f);
    strike_.assign (n, 0.0f);
    tail_.assign (n, 0.0f);
    env_.assign (n, 0.0f);
    wet_.assign (n, 0.0f);

    input_.prepare (sampleRate_, maxBlockSize_);
    brain_.prepare (sampleRate_, maxBlockSize_);
    temporal_.prepare (sampleRate_, maxBlockSize_);
    ampPrep_.prepare (sampleRate_, maxBlockSize_);
    limiter_.prepare (sampleRate_);

    mixS_.prepare (sampleRate_, 15.0f, 1.0f);
    outS_.prepare (sampleRate_, 15.0f, 0.0f);
    reset();
}

void GlitchKnightEngine::reset() noexcept
{
    input_.reset();
    brain_.reset();
    temporal_.reset();
    ampPrep_.reset();
    limiter_.reset();
    engageGain_ = 0.0f;
    instGain_ = 0.0f;
    inPeakDb_.store (-200.0f, std::memory_order_relaxed);
    outPeakDb_.store (-200.0f, std::memory_order_relaxed);
    rmsDb_.store (-200.0f, std::memory_order_relaxed);
    brainStrike_.store (0.0f, std::memory_order_relaxed);
    brainTail_.store (0.0f, std::memory_order_relaxed);
    brainEnv_.store (0.0f, std::memory_order_relaxed);
    siegeActive_.store (false, std::memory_order_relaxed);
    engaged_.store (true, std::memory_order_relaxed);
    inClip_.store (false, std::memory_order_relaxed);
    channels_.store (0, std::memory_order_relaxed);
}

void GlitchKnightEngine::processBlock (const float* const* input, float* const* output,
                                       int numChannels, int numSamples,
                                       const ParameterSnapshot& params,
                                       double bpm,
                                       const juce::MidiBuffer* midi) noexcept
{
    juce::ScopedNoDenormals noDenormals;
    if (numChannels <= 0 || numSamples <= 0)
        return;
    numSamples = std::min (numSamples, maxBlockSize_);

    // Input telemetry and mono wet source.
    float inPeak = 0.0f;
    double inSumSq = 0.0;
    bool clip = false;
    for (int i = 0; i < numSamples; ++i)
    {
        if (numChannels == 1)
        {
            mono_[(size_t) i] = input[0][i];
        }
        else
        {
            mono_[(size_t) i] = 0.5f * (input[0][i] + input[1][i]);
        }
    }
    for (int ch = 0; ch < numChannels; ++ch)
    {
        for (int i = 0; i < numSamples; ++i)
        {
            const float x = input[ch][i];
            inPeak = std::max (inPeak, std::abs (x));
            inSumSq += double (x) * double (x);
            if (std::abs (x) >= 1.0f || ! std::isfinite (x)) clip = true;
        }
    }

    // Strict bit-exact bypass once the engage fade has fully completed.
    if (! params.core_engage && engageGain_ <= 0.0f)
    {
        for (int ch = 0; ch < numChannels; ++ch)
            std::copy (input[ch], input[ch] + numSamples, output[ch]);

        const float peakDb = gainToDb (inPeak);
        inPeakDb_.store (peakDb, std::memory_order_relaxed);
        outPeakDb_.store (peakDb, std::memory_order_relaxed);
        rmsDb_.store (gainToDb ((float) std::sqrt (inSumSq / (double (numChannels * numSamples)) + 1.0e-24)),
                      std::memory_order_relaxed);
        brainStrike_.store (0.0f, std::memory_order_relaxed);
        brainTail_.store (0.0f, std::memory_order_relaxed);
        brainEnv_.store (0.0f, std::memory_order_relaxed);
        siegeActive_.store (false, std::memory_order_relaxed);
        engaged_.store (false, std::memory_order_relaxed);
        inClip_.store (clip, std::memory_order_relaxed);
        seamJump_.store (0.0f, std::memory_order_relaxed);
        seamCount_.store (0, std::memory_order_relaxed);
        channels_.store (numChannels, std::memory_order_relaxed);
        return;
    }

    if (midi != nullptr && params.adv_brain_midi)
    {
        for (const auto meta : *midi)
        {
            const auto msg = meta.getMessage();
            if (msg.isNoteOn())
                brain_.noteOn();
        }
    }

    input_.process (mono_.data(), clean_.data(), numSamples, params);
    brain_.process (clean_.data(), numSamples, params,
                    strike_.data(), tail_.data(), env_.data());

    const double safeBpm = bpm > 1.0 ? bpm : 120.0;
    temporal_.process (clean_.data(), wet_.data(), numSamples, params,
                       env_.data(), safeBpm);
    ampPrep_.process (wet_.data(), clean_.data(), strike_.data(), numSamples, params);

    mixS_.setTarget (params.sys_mix / 100.0f);
    outS_.setTarget (params.sys_output_db);

    const float engageStep = float (1.0 / (0.008 * sampleRate_));
    const float instCoeff = float (std::exp (-1.0 / (sampleRate_ * 0.015)));
    const int instinct = std::min (2, std::max (0, params.core_instinct));
    float strikeMax = 0.0f, tailMax = 0.0f, envMax = 0.0f;

    for (int i = 0; i < numSamples; ++i)
    {
        if (params.core_engage)
            engageGain_ = std::min (1.0f, engageGain_ + engageStep);
        else
            engageGain_ = std::max (0.0f, engageGain_ - engageStep);

        const float target = instinct == 0 ? 1.0f
                           : instinct == 1 ? tail_[(size_t) i]
                                           : strike_[(size_t) i];
        instGain_ = instCoeff * instGain_ + (1.0f - instCoeff) * target;

        const float mix = clamp01 (mixS_.next());
        const float outGain = dbToGain (outS_.next());
        const float wetMono = wet_[(size_t) i] * instGain_;
        const float processed = (mono_[(size_t) i] * (1.0f - mix) + wetMono * mix) * outGain;

        for (int ch = 0; ch < numChannels; ++ch)
        {
            const float dry = input[ch][i];
            output[ch][i] = dry + engageGain_ * (processed - dry);
        }

        strikeMax = std::max (strikeMax, strike_[(size_t) i]);
        tailMax = std::max (tailMax, tail_[(size_t) i]);
        envMax = std::max (envMax, env_[(size_t) i]);
    }

    // Safety limiter is the final stage, after SYS_OUTPUT.
    float outPeak = 0.0f;
    double outSumSq = 0.0;
    for (int ch = 0; ch < numChannels; ++ch)
    {
        limiter_.process (output[ch], numSamples);
        for (int i = 0; i < numSamples; ++i)
        {
            const float y = output[ch][i];
            outPeak = std::max (outPeak, std::abs (y));
            outSumSq += double (y) * double (y);
        }
    }

    inPeakDb_.store (gainToDb (inPeak), std::memory_order_relaxed);
    outPeakDb_.store (gainToDb (outPeak), std::memory_order_relaxed);
    rmsDb_.store (gainToDb ((float) std::sqrt (outSumSq / (double (numChannels * numSamples)) + 1.0e-24)),
                  std::memory_order_relaxed);
    brainStrike_.store (strikeMax, std::memory_order_relaxed);
    brainTail_.store (tailMax, std::memory_order_relaxed);
    brainEnv_.store (envMax, std::memory_order_relaxed);
    siegeActive_.store (temporal_.isSiegeActive(), std::memory_order_relaxed);
    engaged_.store (engageGain_ > 0.0001f, std::memory_order_relaxed);
    inClip_.store (clip, std::memory_order_relaxed);
    seamJump_.store (temporal_.getMaxSeamJump(), std::memory_order_relaxed);
    seamCount_.store (temporal_.getSeamCount(), std::memory_order_relaxed);
    channels_.store (numChannels, std::memory_order_relaxed);
}
} // namespace gk
