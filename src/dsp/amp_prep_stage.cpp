#include "amp_prep_stage.h"

#include <cmath>

namespace gk
{
void AmpPrepStage::prepare (double sampleRate, int maxBlockSize) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    oversampler_ = std::make_unique<juce::dsp::Oversampling<float>> (
        1, 1, juce::dsp::Oversampling<float>::filterHalfBandPolyphaseIIR, true, false);
    oversampler_->initProcessing ((size_t) std::max (1, maxBlockSize));
    osScratch_.setSize (1, std::max (1, maxBlockSize));

    driveS_.prepare (sr_, 15.0f, 0.0f);
    purgeS_.prepare (sr_, 50.0f, 0.3f);
    hpfS_.prepare (sr_, 50.0f, 30.0f);
    lpfS_.prepare (sr_, 50.0f, 20000.0f);
    midFreqS_.prepare (sr_, 50.0f, 2200.0f);
    midGainS_.prepare (sr_, 50.0f, 0.0f);
    pickS_.prepare (sr_, 15.0f, 0.5f);
    biasCoeff_ = float (std::exp (-1.0 / (sr_ * 0.010)));
    reset();
}

void AmpPrepStage::reset() noexcept
{
    hpf_.reset(); lpf_.reset(); mid_.reset(); pickHpf_.reset();
    preDc_.reset();
    if (oversampler_ != nullptr) oversampler_->reset();
    bias_ = 0.0f;
}

void AmpPrepStage::process (float* wet, const float* clean, const float* strike,
                            int numSamples, const ParameterSnapshot& p) noexcept
{
    driveS_.setTarget (p.adv_pre_sat_drive / 100.0f);
    purgeS_.setTarget (p.core_purge);
    hpfS_.setTarget (p.adv_hpf_manual_hz);
    lpfS_.setTarget (p.adv_lpf_manual_hz);
    midFreqS_.setTarget (p.adv_mid_freq_hz);
    midGainS_.setTarget (p.adv_mid_gain_db);
    pickS_.setTarget (p.adv_pick_blend / 100.0f);

    const float drive = clamp01 (driveS_.next());
    const float pick = clamp01 (pickS_.next());

    // Block peak for the Zero-Signal Bias Gate.
    float blockPeak = 0.0f;
    for (int i = 0; i < numSamples; ++i) blockPeak = std::max (blockPeak, std::abs (wet[i]));
    const float blockDb = gainToDb (blockPeak);
    const float biasTarget = 0.35f * drive * clamp01 ((blockDb + 75.0f) / 10.0f);

    if (drive > 1.0e-4f)
    {
        const float t = clamp01 (drive / 0.05f);
        float* dry = osScratch_.getWritePointer (0);
        if (t < 1.0f)
            std::copy (wet, wet + numSamples, dry);

        // 2x oversampled asymmetric Zero-Point shaper.
        float* chans[1] = { wet };
        juce::dsp::AudioBlock<float> block (chans, 1, (size_t) numSamples);
        auto up = oversampler_->processSamplesUp (block);

        const float G = 1.0f + 8.0f * drive;
        const int upN = (int) up.getNumSamples();
        for (int i = 0; i < upN; ++i)
        {
            bias_ = biasCoeff_ * bias_ + (1.0f - biasCoeff_) * biasTarget;
            const float x = up.getSample (0, (size_t) i);
            const float off = std::tanh (G * (0.25f * bias_) + bias_);
            const float y = std::tanh (G * (x + 0.25f * bias_) + bias_) - off;
            up.setSample (0, (size_t) i, y);
        }
        oversampler_->processSamplesDown (block);

        // Internal DC blocker after the shaper.
        for (int i = 0; i < numSamples; ++i)
            wet[i] = preDc_.process (wet[i]);

        // Smooth crossfade between dry pass and 2x shaper on drive in [0 .. 0.05].
        if (t < 1.0f)
            for (int i = 0; i < numSamples; ++i)
                wet[i] = (1.0f - t) * dry[i] + t * wet[i];
    }
    else
    {
        bias_ = biasCoeff_ * bias_ + (1.0f - biasCoeff_) * 0.0f;
    }

    // PURGE EQ (always active).
    const float purge = clamp01 (purgeS_.next());
    float hpfHz, lpfHz, midHz, midDb;
    if (p.adv_purge_link)
    {
        hpfHz = 30.0f * std::pow (280.0f / 30.0f, purge);
        lpfHz = 18000.0f * std::pow (5200.0f / 18000.0f, purge);
        midHz = 2200.0f;
        midDb = 4.5f * purge;
    }
    else
    {
        hpfHz = hpfS_.next();
        lpfHz = lpfS_.next();
        midHz = midFreqS_.next();
        midDb = midGainS_.next();
    }
    hpf_.setHighpass (sr_, hpfHz);
    lpf_.setLowpass (sr_, std::min (lpfHz, float (sr_ * 0.45)));
    mid_.setPeaking (sr_, midHz, 1.1f, midDb);

    for (int i = 0; i < numSamples; ++i)
    {
        float y = hpf_.process (wet[i]);
        y = lpf_.process (y);
        y = mid_.process (y);
        wet[i] = y;
    }

    // Transient Pick-Tap from the clean Stage 0 signal.
    if (pick > 1.0e-4f)
    {
        pickHpf_.setHighpass (sr_, 1200.0f);
        for (int i = 0; i < numSamples; ++i)
        {
            const float tap = pickHpf_.process (clean[i]);
            wet[i] += pick * 0.6f * tap * strike[i];
        }
    }
}
} // namespace gk
