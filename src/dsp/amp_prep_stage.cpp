#include "amp_prep_stage.h"
#include "dsp_utils.h"

#include <cmath>
#include <algorithm>

namespace gk
{
void AmpPrepStage::prepare (double sampleRate, int maxBlockSize) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    const auto mb = (size_t) std::max (1, maxBlockSize);

    oversampler_ = std::make_unique<juce::dsp::Oversampling<float>> (
        1, 1, juce::dsp::Oversampling<float>::filterHalfBandPolyphaseIIR, true, false);
    oversampler_->initProcessing (mb);

    // Identical instance for the SYS_MIX dry branch (allpass phase match).
    aligner_ = std::make_unique<juce::dsp::Oversampling<float>> (
        2, 1, juce::dsp::Oversampling<float>::filterHalfBandPolyphaseIIR, true, false);
    aligner_->initProcessing (mb);

    osScratch_.setSize (1, std::max (1, maxBlockSize));

    driveS_.prepare (sr_, 15.0f, 0.0f);
    purgeS_.prepare (sr_, 50.0f, 0.3f);
    hpfS_.prepare (sr_, 50.0f, 40.0f);
    lpfS_.prepare (sr_, 50.0f, 20000.0f);
    midFreqS_.prepare (sr_, 50.0f, 2200.0f);
    midGainS_.prepare (sr_, 50.0f, 0.0f);
    pickS_.prepare (sr_, 15.0f, 0.5f);
    biasCoeff_ = float (std::exp (-1.0 / (sr_ * 0.010)));
    pickBp_.setBandpass (sr_, 2500.0f, 0.85f);
    reset();
}

void AmpPrepStage::reset() noexcept
{
    hpf6_.reset();
    lpf_.reset();
    mid_.reset();
    pickBp_.reset();
    preDc_.reset();
    if (oversampler_ != nullptr) oversampler_->reset();
    if (aligner_ != nullptr) aligner_->reset();
    bias_ = 0.0f;
}

void AmpPrepStage::alignDry (float* left, float* right, int numSamples) noexcept
{
    if (numSamples <= 0 || aligner_ == nullptr)
        return;
    float* chans[2] = { left, right };
    const int nch = right != nullptr ? 2 : 1;
    juce::dsp::AudioBlock<float> block (chans, (size_t) nch, (size_t) numSamples);
    auto up = aligner_->processSamplesUp (block);
    (void) up;
    aligner_->processSamplesDown (block);
}

void AmpPrepStage::process (float* wet, const float* clean, const float* strike,
                            int numSamples, const ParameterSnapshot& p) noexcept
{
    if (numSamples <= 0)
        return;

    driveS_.setTarget (p.adv_pre_sat_drive / 100.0f);
    purgeS_.setTarget (p.core_purge);
    hpfS_.setTarget (p.adv_hpf_manual_hz);
    lpfS_.setTarget (p.adv_lpf_manual_hz);
    midFreqS_.setTarget (p.adv_mid_freq_hz);
    midGainS_.setTarget (p.adv_mid_gain_db);
    pickS_.setTarget (p.adv_pick_blend / 100.0f);

    const float drive = clamp01 (driveS_.advance (numSamples));
    const float pick = clamp01 (pickS_.advance (numSamples));

    // Block peak for the Zero-Signal Bias Gate.
    float blockPeak = 0.0f;
    for (int i = 0; i < numSamples; ++i)
        blockPeak = std::max (blockPeak, std::abs (wet[i]));
    const float blockDb = gainToDb (blockPeak);
    const float biasTarget = 0.35f * drive * clamp01 ((blockDb + 75.0f) / 10.0f);

    // 2x oversampled asymmetric Zero-Point shaper. The drive ramp is blended
    // at 2x, which removes the half-band phase comb of the old base-rate mix.
    // At drive = 0 the stage is a true bypass (no oversampler, no latency).
    const float t = clamp01 (drive / 0.05f);
    const float G = 1.0f + 8.0f * drive;
    preSatActive_ = drive > 1.0e-4f;

    if (preSatActive_)
    {
        float* chans[1] = { wet };
        juce::dsp::AudioBlock<float> block (chans, 1, (size_t) numSamples);
        auto up = oversampler_->processSamplesUp (block);

        const int upN = (int) up.getNumSamples();
        for (int i = 0; i < upN; ++i)
        {
            bias_ = biasCoeff_ * bias_ + (1.0f - biasCoeff_) * biasTarget;
            const float x = up.getSample (0, (size_t) i);
            const float off = fastTanh (G * (0.25f * bias_) + bias_);
            const float shaped = fastTanh (G * (x + 0.25f * bias_) + bias_) - off;
            const float y = t < 1.0f ? (1.0f - t) * x + t * shaped : shaped;
            up.setSample (0, (size_t) i, y);
        }
        oversampler_->processSamplesDown (block);

        for (int i = 0; i < numSamples; ++i)
            wet[i] = preDc_.process (wet[i]);
    }
    else
    {
        bias_ = biasCoeff_ * bias_;
    }

    // PURGE EQ. In linked mode PURGE = 0 is a true bypass: no residual
    // 18 kHz low-pass phase shift when the macro is fully off.
    const float purge = clamp01 (purgeS_.advance (numSamples));
    const bool eqActive = ! p.adv_purge_link || purge > 1.0e-4f;
    if (eqActive)
    {
        float hpfHz, lpfHz, midHz, midDb;
        if (p.adv_purge_link)
        {
            hpfHz = 40.0f * std::pow (220.0f / 40.0f, purge);
            const bool bright = p.core_order != 1 && p.core_order != 2;
            const float top = bright ? 18000.0f : 10000.0f;
            const float bottom = bright ? 5200.0f : 4800.0f;
            lpfHz = top * std::pow (bottom / top, purge);
            midHz = 2200.0f;
            midDb = 4.5f * purge;
        }
        else
        {
            hpfHz = hpfS_.advance (numSamples);
            lpfHz = lpfS_.advance (numSamples);
            midHz = midFreqS_.advance (numSamples);
            midDb = midGainS_.advance (numSamples);
        }
        hpf6_.setCutoff (sr_, std::min (hpfHz, float (sr_ * 0.2)));
        lpf_.setLowpass (sr_, std::min (lpfHz, float (sr_ * 0.45)));
        mid_.setPeaking (sr_, midHz, 1.1f, midDb);

        for (int i = 0; i < numSamples; ++i)
        {
            float y = hpf6_.process (wet[i]);
            y = lpf_.process (y);
            y = mid_.process (y);
            wet[i] = y;
        }
    }
    else
    {
        // Still advance the manual smoothers so unlinked edits stay smooth.
        (void) hpfS_.advance (numSamples);
        (void) lpfS_.advance (numSamples);
        (void) midFreqS_.advance (numSamples);
        (void) midGainS_.advance (numSamples);
    }

    // In-line dynamic Pick-Tap: a peaking boost at 2.5 kHz driven by STRIKE.
    // At STRIKE = 0 the gain is exactly 0 dB, so the filter is transparent.
    if (pick > 1.0e-4f)
    {
        for (int i = 0; i < numSamples; ++i)
        {
            const float gDb = 6.0f * pick * clamp01 (strike[i]);
            const float g = std::pow (10.0f, gDb / 20.0f) - 1.0f;
            const float bp = pickBp_.process (wet[i]);
            wet[i] += g * bp;
        }
    }
    (void) clean;
}
} // namespace gk
