#include "di_brain.h"

#include <cmath>

namespace gk
{
void DiBrain::prepare (double sampleRate, int) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    loSmooth_.prepare (sr_, 60.0f, 150.0f);
    hiSmooth_.prepare (sr_, 60.0f, 4000.0f);
    attSmooth_.prepare (sr_, 60.0f, 5.0f);
    relSmooth_.prepare (sr_, 60.0f, 100.0f);
    sensSmooth_.prepare (sr_, 15.0f, 50.0f);
    midiDecay_ = float (std::exp (-1.0 / (sr_ * 0.150)));
    strikeSmooth_.prepare (sr_, 1.0f, 40.0f);
    strikeHold_.prepare (sr_, 1.0f, 220.0f);
    tailSmooth_.prepare (sr_, 40.0f, 220.0f);
    actEnv_.prepare (sr_, 2.0f, 15.0f);
    noiseRelease_ = float (std::exp (-1.0 / (sr_ * 3.0)));
    toneLoEnv_.prepare (sr_, 5.0f, 80.0f);
    toneHiEnv_.prepare (sr_, 5.0f, 80.0f);
    holdSamples_ = std::max (1, int (0.020 * sr_));
    bpfLo_ = bpfHi_ = attackMs_ = releaseMs_ = -1.0f;
    reset();
}

void DiBrain::reset() noexcept
{
    bpf_.reset();
    toneLo_.reset();
    toneHi_.reset();
    attFast_.reset();
    attSlow_.reset();
    relSlow_.reset();
    relFast_.reset();
    toneLoEnv_.reset();
    toneHiEnv_.reset();
    strikeSmooth_.reset();
    strikeHold_.reset();
    tailSmooth_.reset();
    actEnv_.reset();
    noiseE_ = 0.0f;
    midiEnv_ = 0.0f;
    holdCounter_ = 0;
}

void DiBrain::process (const float* in, int numSamples, const ParameterSnapshot& p,
                       float* strike, float* tail, float* envelope) noexcept
{
    loSmooth_.setTarget (p.adv_brain_bpf_lo);
    hiSmooth_.setTarget (p.adv_brain_bpf_hi);
    attSmooth_.setTarget (p.adv_brain_attack_ms);
    relSmooth_.setTarget (p.adv_brain_release_ms);
    sensSmooth_.setTarget (p.adv_brain_sens);

    const float lo = loSmooth_.advance (numSamples);
    const float hi = std::max (lo * 1.5f, hiSmooth_.advance (numSamples));
    if (std::abs (lo - bpfLo_) > 0.5f || std::abs (hi - bpfHi_) > 0.5f)
    {
        bpf_.setBandpass (sr_, std::sqrt (lo * hi), 0.7071f);
        // Spectral-tilt bands: low-mid tonal window vs finger-scrape band.
        toneLo_.setBandpass (sr_, std::sqrt (lo * 1200.0f), 1.0f);
        toneHi_.setBandpass (sr_, std::sqrt (2500.0f * hi), 0.7f);
        bpfLo_ = lo;
        bpfHi_ = hi;
    }

    const float attack = attSmooth_.advance (numSamples);
    const float release = relSmooth_.advance (numSamples);
    if (std::abs (attack - attackMs_) > 0.05f || std::abs (release - releaseMs_) > 0.05f)
    {
        const float slowAtt = std::max (15.0f, attack * 2.0f);
        attFast_.prepare (sr_, attack, 30.0f);
        attSlow_.prepare (sr_, slowAtt, 30.0f);
        relSlow_.prepare (sr_, 15.0f, release);
        relFast_.prepare (sr_, 15.0f, 15.0f);
        attackMs_ = attack;
        releaseMs_ = release;
    }

    const float s = clamp01 (sensSmooth_.advance (numSamples) / 100.0f);
    const float thr = 5.0f - 3.0f * s;
    const float span = 13.0f - 3.0f * s;
    const bool midiOn = p.adv_brain_midi;

    for (int i = 0; i < numSamples; ++i)
    {
        const float x = in[i];
        const float bp = bpf_.process (x);
        const float fastE = attFast_.process (bp);
        const float slowE = attSlow_.process (bp);
        const float deltaDb = 20.0f * std::log10 ((fastE + 1.0e-12f)
                                                  / (slowE + 1.0e-12f));
        float raw = clamp01 ((deltaDb - thr) / span);
        if (fastE < 1.0e-4f) raw = 0.0f;
        const float st = strikeSmooth_.process (raw);
        const float hold = strikeHold_.process (raw);

        const float loE = toneLoEnv_.process (toneLo_.process (x));
        const float hiE = toneHiEnv_.process (toneHi_.process (x));
        const float tiltDb = 20.0f * std::log10 ((loE + 1.0e-12f) / (hiE + 1.0e-12f));
        noiseE_ = loE > noiseE_ ? loE : noiseE_ * noiseRelease_;
        const float noiseRatio = loE / (noiseE_ + 1.0e-12f);
        const float noiseGate = clamp01 ((noiseRatio - 0.1f) / 4.0f);
        const float tiltGate = clamp01 ((tiltDb + 18.0f) / 24.0f);

        if (noiseGate > 0.05f)
            holdCounter_ = std::min (holdSamples_, holdCounter_ + 1);
        else
            holdCounter_ = 0;
        const float holdGate = float (holdCounter_) / float (holdSamples_);

        const float rs = relSlow_.process (bp);
        const float rf = relFast_.process (bp);
        const float tailDelta = 20.0f * std::log10 ((rs + 1.0e-12f) / (rf + 1.0e-12f));
        const float tailCore = clamp01 ((tailDelta - 0.5f) / 6.0f);

        const float tailRaw = tailCore * noiseGate * tiltGate * holdGate
                              * clamp01 (1.0f - 0.9f * hold);
        const float tailSmoothVal = tailSmooth_.process (tailRaw);

        const float actDb = 20.0f * std::log10 (actEnv_.process (x) + 1.0e-9f);

        float stOut = st;
        if (midiOn)
        {
            stOut = std::max (stOut, midiEnv_);
            midiEnv_ *= midiDecay_;
        }

        strike[i] = clamp01 (stOut);
        tail[i] = clamp01 (tailSmoothVal);
        envelope[i] = clamp01 ((actDb + 60.0f) / 60.0f);
    }
}
} // namespace gk
