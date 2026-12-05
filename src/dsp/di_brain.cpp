#include "di_brain.h"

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
    tailSmooth_.prepare (sr_, 150.0f, 300.0f);
    actEnv_.prepare (sr_, 2.0f, 15.0f);
    slowRef_.prepare (sr_, 100.0f, 3000.0f, -55.0f);
    actRef_.prepare (sr_, 100.0f, 3000.0f, -55.0f);
    bpfLo_ = bpfHi_ = attackMs_ = releaseMs_ = -1.0f;
    reset();
}

void DiBrain::reset() noexcept
{
    bpf_.reset();
    fastEnv_.reset();
    slowEnv_.reset();
    strikeSmooth_.reset();
    strikeHold_.reset();
    tailSmooth_.reset();
    actEnv_.reset();
    slowRef_.reset();
    actRef_.reset();
    midiEnv_ = 0.0f;
}

void DiBrain::process (const float* in, int numSamples, const ParameterSnapshot& p,
                       float* strike, float* tail, float* envelope) noexcept
{
    loSmooth_.setTarget (p.adv_brain_bpf_lo);
    hiSmooth_.setTarget (p.adv_brain_bpf_hi);
    attSmooth_.setTarget (p.adv_brain_attack_ms);
    relSmooth_.setTarget (p.adv_brain_release_ms);
    sensSmooth_.setTarget (p.adv_brain_sens);

    const float lo = loSmooth_.next();
    const float hi = std::max (lo * 1.5f, hiSmooth_.next());
    if (std::abs (lo - bpfLo_) > 0.5f || std::abs (hi - bpfHi_) > 0.5f)
    {
        bpf_.setBandpass (sr_, std::sqrt (lo * hi), 0.7071f);
        bpfLo_ = lo;
        bpfHi_ = hi;
    }

    const float attack = attSmooth_.next();
    const float release = relSmooth_.next();
    if (std::abs (attack - attackMs_) > 0.05f || std::abs (release - releaseMs_) > 0.05f)
    {
        fastEnv_.prepare (sr_, attack, std::max (attack, 8.0f));
        slowEnv_.prepare (sr_, release * 0.4f, release);
        attackMs_ = attack;
        releaseMs_ = release;
    }

    const float s = clamp01 (sensSmooth_.next() / 100.0f);
    const float thr = 5.0f - 3.0f * s;
    const float span = 13.0f - 3.0f * s;
    const bool midiOn = p.adv_brain_midi;

    for (int i = 0; i < numSamples; ++i)
    {
        const float x = in[i];
        const float bp = bpf_.process (x);
        const float fastDb = gainToDb (fastEnv_.process (bp));
        const float slowDb = gainToDb (slowEnv_.process (bp));
        const float delta = fastDb - slowDb;

        float raw = clamp01 ((delta - thr) / span);
        if (fastDb < -80.0f) raw = 0.0f;
        const float st = strikeSmooth_.process (raw);
        const float hold = strikeHold_.process (raw);

        const float ref = slowRef_.process (slowDb);
        const float silenceGate = clamp01 ((slowDb + 90.0f) / 12.0f);
        const float slowActive = clamp01 ((slowDb - ref + 30.0f) / 20.0f) * silenceGate;
        const float tailRaw = slowActive * clamp01 (1.0f - hold);
        const float tailSmoothVal = tailSmooth_.process (tailRaw);

        const float actDb = gainToDb (actEnv_.process (x));
        const float actRef = actRef_.process (actDb);
        const float actGate = clamp01 ((actDb - actRef + 25.0f) / 15.0f);

        float stOut = st;
        if (midiOn)
        {
            stOut = std::max (stOut, midiEnv_);
            midiEnv_ *= midiDecay_;
        }

        strike[i] = clamp01 (stOut);
        tail[i] = clamp01 (tailSmoothVal * actGate);
        envelope[i] = clamp01 ((actDb + 60.0f) / 60.0f);
    }
}
} // namespace gk
