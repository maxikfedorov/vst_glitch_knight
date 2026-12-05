#include "harmonic_mutator.h"
#include "dsp_utils.h"

#include <cmath>
#include <algorithm>

namespace gk
{
namespace
{
constexpr float kTwoPi = 6.283185307179586f;

constexpr float kScream[7] = { -12.0f, -1.0f, 0.0f, 1.0f, 6.0f, 11.0f, 12.0f };
constexpr float kCyberRing[7] = { 20.0f, 110.0f, 300.0f, 700.0f, 1200.0f, 2500.0f, 5000.0f };
constexpr float kCyberFs[7] = { -1000.0f, -500.0f, -100.0f, 0.0f, 250.0f, 600.0f, 1000.0f };
constexpr float kShardMs[7] = { 1.5f, 3.0f, 5.0f, 8.0f, 12.0f, 18.0f, 25.0f };
constexpr float kForgeNote[7] = { 28.0f, 34.0f, 40.0f, 46.0f, 52.0f, 58.0f, 64.0f };
constexpr float kVeilCents[7] = { -50.0f, -25.0f, -8.0f, 0.0f, 8.0f, 25.0f, 50.0f };

// Static per-mode trim, calibrated at CORE_WRATH = 50% on the reference DI.
// FORGE is deliberately boosted because a resonator extracts much less RMS
// than the input; VEIL is attenuated because its lo-fi stage is dense.
constexpr float kTrim[5] = { 1.47f, 1.57f, 1.29f, 2.04f, 0.26f };

float interp7 (const float* table, float v) noexcept
{
    v = clamp01 (v) * 6.0f;
    int i = int (v);
    if (i > 5) i = 5;
    const float f = v - float (i);
    return table[i] + (table[i + 1] - table[i]) * f;
}

float midiHz (float note) noexcept
{
    return 440.0f * std::pow (2.0f, (note - 69.0f) / 12.0f);
}
} // namespace

void HarmonicMutator::Slot::prepare (double sr, int maxBlock) noexcept
{
    pitch.prepare (sr, maxBlock);
    cyber.prepare (sr, maxBlock);
    comb.prepare (sr, maxBlock);
    crush.prepare (sr, maxBlock);
    a.assign ((size_t) std::max (1, maxBlock), 0.0f);
    b.assign ((size_t) std::max (1, maxBlock), 0.0f);
    delay.assign ((size_t) std::max (1, maxBlock), 0.0f);
    reset (0x12345678u);
}

void HarmonicMutator::Slot::reset (uint32_t seed) noexcept
{
    pitch.reset();
    cyber.reset();
    comb.reset();
    crush.reset();
    rng = seed != 0u ? seed : 0x12345678u;
    packetCounter = 0.0f;
    packetTarget = 0.0f;
    packetDelay = 0.0f;
    dropoutTimer = 0.0f;
    dropoutLeft = 0.0f;
    dropoutLength = 0.0f;
    dropoutDepth = 0.0f;
    dropoutPhase = 0.0f;
}

float HarmonicMutator::Slot::nextRand() noexcept
{
    uint32_t x = rng;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    rng = x;
    return float (x & 0x00FFFFFFu) / float (0x01000000u);
}

void HarmonicMutator::prepare (double sampleRate, int maxBlockSize) noexcept
{
    sr_ = std::max (1.0, sampleRate);
    const int mb = std::max (1, maxBlockSize);
    slots_[0].prepare (sr_, mb);
    slots_[1].prepare (sr_, mb);
    slots_[0].reset (0x12345678u);
    slots_[1].reset (0xA5C3E1F7u);
    bufA_.assign ((size_t) mb, 0.0f);
    bufB_.assign ((size_t) mb, 0.0f);
    warmSamples_ = std::max (1, int (std::lround (0.018 * sr_)));
    fadeSamples_ = std::max (1, int (std::lround (0.020 * sr_)));
    active_ = 0;
    target_ = 0;
    phase_ = Phase::Idle;
    switchCounter_ = 0;
    veilDropoutTotal_ = 0;
    veilSamplesTotal_ = 0;
}

void HarmonicMutator::reset() noexcept
{
    slots_[0].reset (0x12345678u);
    slots_[1].reset (0xA5C3E1F7u);
    active_ = 0;
    target_ = 0;
    phase_ = Phase::Idle;
    switchCounter_ = 0;
    veilDropoutTotal_ = 0;
    veilSamplesTotal_ = 0;
}

void HarmonicMutator::setModeImmediate (int mode) noexcept
{
    const int m = std::min (4, std::max (0, mode));
    slots_[0].mode = m;
    slots_[1].mode = m;
    slots_[0].reset (0x12345678u);
    slots_[1].reset (0xA5C3E1F7u);
    active_ = 0;
    target_ = 0;
    phase_ = Phase::Idle;
    switchCounter_ = 0;
}

void HarmonicMutator::processSlot (Slot& slot, const float* in, float* out,
                                   int numSamples, const ParameterSnapshot& p,
                                   const MutatorMidiState& midi) noexcept
{
    const float w = clamp01 (p.core_wrath);
    const float decay = clamp01 (p.core_decay);
    float discord = p.core_discord;

    if (midi.follow && midi.haveNote)
    {
        const float span = float (std::max (1, midi.noteMax - midi.noteMin));
        discord = clamp01 ((float (midi.note) - float (midi.noteMin)) / span);
    }

    const float trim = kTrim[std::min (4, std::max (0, slot.mode))];

    switch (slot.mode)
    {
        case 0: // I. SCREAM
        {
            const float semis = interp7 (kScream, discord);
            slot.pitch.process (in, slot.a.data(), numSamples, semis,
                                p.adv_pitch_micro,
                                clamp01 (p.adv_pitch_mix / 100.0f),
                                p.adv_pitch_smooth, 0.0f, 0.0f, 0.0f,
                                0.0f, 0.0f, true);
            const float fb = std::min (0.985f, std::max (0.0f, p.adv_comb_feedback / 100.0f));
            const float d = std::min (25.0f, std::max (1.5f, p.adv_comb_delay_ms))
                            * 0.001f * float (sr_);
            const float modDepth = 0.6f * decay * 0.001f * float (sr_);
            const float modHz = 0.35f + 2.2f * decay;
            slot.comb.process (slot.a.data(), slot.b.data(), numSamples, d, fb,
                               5200.0f, 1.2f, modDepth, modHz, 0.0f);
            for (int i = 0; i < numSamples; ++i)
            {
                const float y = (1.0f - 0.35f * w) * slot.a[(size_t) i]
                              + 0.35f * w * slot.b[(size_t) i]
                              + 0.12f * (slot.b[(size_t) i] - slot.a[(size_t) i]);
                slot.b[(size_t) i] = 0.85f * y + 0.15f * in[i];
            }
            break;
        }
        case 1: // II. CYBER
        {
            const float ring = interp7 (kCyberRing, discord);
            const float shift = interp7 (kCyberFs, discord);
            const float morph = clamp01 (p.adv_ring_fs_morph / 100.0f);
            const float lfoHz = 0.4f + 2.0f * decay;
            const float lfoDepth = 0.12f * decay;
            slot.cyber.process (in, slot.a.data(), numSamples, ring, shift, morph,
                                lfoHz, lfoDepth);
            const float bits = std::min (16.0f, std::max (4.0f, float (p.adv_bit_depth)));
            const float red = std::min (64.0f, std::max (1.0f, p.adv_sr_reduce));
            const float cmix = clamp01 (p.adv_crush_mix / 100.0f);
            slot.crush.process (slot.a.data(), slot.b.data(), numSamples,
                                bits, red, cmix, false, decay);
            break;
        }
        case 2: // III. SHARD
        {
            const float baseMs = interp7 (kShardMs, discord);
            const float jump = (0.012f + 0.040f * decay) * float (sr_);
            const float coeff = float (std::exp (-1.0 / (sr_ * 0.002)));
            if (slot.packetDelay <= 0.0f)
                slot.packetDelay = baseMs;
            for (int i = 0; i < numSamples; ++i)
            {
                if (slot.packetCounter <= 0.0f)
                {
                    slot.packetTarget = baseMs * (0.65f + 0.9f * slot.nextRand());
                    slot.packetCounter = jump * (0.75f + 0.5f * slot.nextRand());
                }
                slot.packetDelay = coeff * slot.packetDelay
                                 + (1.0f - coeff) * slot.packetTarget;
                slot.delay[(size_t) i] = std::max (2.0f,
                    slot.packetDelay * 0.001f * float (sr_) + 1.0f);
                slot.packetCounter -= 1.0f;
            }
            slot.comb.processVariable (in, slot.a.data(), numSamples,
                                       slot.delay.data(), 0.25f + 0.55f * w,
                                       7000.0f, 1.0f, 0.0f);
            // ADV controls only add crush on top of the SHARD character.
            const float bits = std::min (float (p.adv_bit_depth),
                                         4.0f + 11.0f * (1.0f - 0.8f * w));
            const float red = std::max (p.adv_sr_reduce, 1.0f + 3.0f * w);
            const float cmix = clamp01 (std::max (0.5f * w,
                                                  p.adv_crush_mix / 100.0f));
            slot.crush.process (slot.a.data(), slot.b.data(), numSamples,
                                bits, red, cmix, false, decay);
            break;
        }
        case 3: // IV. FORGE
        {
            float note;
            if (midi.follow && midi.haveNote)
                note = std::min (127.0f, std::max (0.0f, float (midi.note) + midi.bendSemis));
            else
                note = interp7 (kForgeNote, discord);
            const float f = std::max (20.0f, midiHz (note));
            const float damp = 2200.0f + 2600.0f * (1.0f - decay);
            const float a = float (std::exp (-kTwoPi * damp / float (sr_)));
            const float w0 = kTwoPi * f / float (sr_);
            const float tau = std::atan2 (a * std::sin (w0), 1.0f - a * std::cos (w0))
                              / std::max (1.0e-6f, w0);
            float d = float (sr_) / f - tau;
            d = std::min (float (sr_) * 0.029f, std::max (2.0f, d));
            const float fb = 0.93f + 0.05f * decay;
            slot.comb.process (in, slot.a.data(), numSamples, d, fb, damp, 1.5f,
                               0.0f, 0.0f, decay);
            for (int i = 0; i < numSamples; ++i)
                slot.b[(size_t) i] = 0.88f * slot.a[(size_t) i] + 0.12f * in[i];
            break;
        }
        default: // V. VEIL
        {
            const float cents = interp7 (kVeilCents, discord);
            const float wowHz = 0.35f + 1.6f * decay;
            const float vibDepth = 0.0015f + 0.0040f * decay;
            const float vib2Depth = 0.0006f + 0.0018f * decay;
            slot.pitch.process (in, slot.a.data(), numSamples, 0.0f, cents, 1.0f,
                                true, 35.0f, vibDepth, wowHz,
                                vib2Depth, wowHz * 2.7f, false);
            const float bits = std::min (float (p.adv_bit_depth),
                                         6.0f + 8.0f * (1.0f - 0.7f * w));
            const float red = std::max (p.adv_sr_reduce, 1.0f + 4.0f * w);
            const float cmix = clamp01 (std::max (0.30f + 0.45f * w,
                                                  p.adv_crush_mix / 100.0f));
            slot.crush.process (slot.a.data(), slot.b.data(), numSamples,
                                bits, red, cmix, false, decay);

            const float duty = std::min (0.15f, std::max (0.0f,
                0.04f * decay + 0.08f * decay * decay * decay));
            const bool countDropout = (&slot == &slots_[active_]);
            for (int i = 0; i < numSamples; ++i)
            {
                float env = 1.0f;
                if (slot.dropoutLeft > 0.0f)
                {
                    slot.dropoutPhase += 1.0f / std::max (1.0f, slot.dropoutLength);
                    env = 1.0f - slot.dropoutDepth * 0.5f
                                * (1.0f - std::cos (kTwoPi * slot.dropoutPhase));
                    slot.dropoutLeft -= 1.0f;
                }
                else if (duty > 0.0f)
                {
                    if (slot.dropoutTimer <= 0.0f)
                    {
                        slot.dropoutLength = (0.006f + 0.004f * slot.nextRand())
                                             * float (sr_);
                        slot.dropoutDepth = (0.35f + 0.55f * slot.nextRand()) * decay;
                        slot.dropoutPhase = 0.0f;
                        slot.dropoutLeft = slot.dropoutLength;
                        slot.dropoutTimer = slot.dropoutLength * (1.0f - duty)
                                            / std::max (1.0e-6f, duty);
                    }
                    else
                    {
                        slot.dropoutTimer -= 1.0f;
                    }
                }
                slot.b[(size_t) i] *= env;
                if (countDropout)
                {
                    ++veilSamplesTotal_;
                    if (env < 0.98f)
                        ++veilDropoutTotal_;
                }
            }
            break;
        }
    }

    for (int i = 0; i < numSamples; ++i)
        out[i] = in[i] + w * (trim * slot.b[(size_t) i] - in[i]);
}

void HarmonicMutator::process (const float* in, float* out, int numSamples,
                               const ParameterSnapshot& p,
                               const MutatorMidiState& midi,
                               const float* instinctDepth) noexcept
{
    if (numSamples <= 0)
        return;
    numSamples = std::min (numSamples, int (bufA_.size()));

    const int requested = std::min (4, std::max (0, p.core_order));
    if (phase_ == Phase::Idle && requested != slots_[active_].mode)
    {
        target_ = 1 - active_;
        slots_[target_].mode = requested;
        slots_[target_].reset (target_ == 0 ? 0x12345678u : 0xA5C3E1F7u);
        phase_ = Phase::Warm;
        switchCounter_ = 0;
    }

    processSlot (slots_[active_], in, bufA_.data(), numSamples, p, midi);
    if (phase_ != Phase::Idle)
        processSlot (slots_[target_], in, bufB_.data(), numSamples, p, midi);

    for (int i = 0; i < numSamples; ++i)
    {
        float wet = bufA_[(size_t) i];
        if (phase_ == Phase::Warm)
        {
            ++switchCounter_;
            if (switchCounter_ >= warmSamples_)
            {
                phase_ = Phase::Fade;
                switchCounter_ = 0;
            }
        }
        else if (phase_ == Phase::Fade)
        {
            const float t = float (switchCounter_ + 1) / float (fadeSamples_);
            wet = (1.0f - t) * bufA_[(size_t) i] + t * bufB_[(size_t) i];
            ++switchCounter_;
            if (switchCounter_ >= fadeSamples_)
            {
                active_ = target_;
                phase_ = Phase::Idle;
                switchCounter_ = 0;
            }
        }

        const float depth = instinctDepth != nullptr ? instinctDepth[i] : 1.0f;
        out[i] = in[i] + depth * (wet - in[i]);
    }
}
} // namespace gk
