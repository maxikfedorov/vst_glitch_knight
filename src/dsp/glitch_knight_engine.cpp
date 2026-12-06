#include "glitch_knight_engine.h"

#include <cmath>
#include <algorithm>
#include <array>

namespace gk
{
namespace
{
struct MidiEvent
{
    int sample = 0;
    juce::MidiMessage message;
};
} // namespace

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
    instDepth_.assign (n, 1.0f);
    pathA_.assign (n, 0.0f);
    pathB_.assign (n, 0.0f);
    tempBuf_.assign (n, 0.0f);
    wetFinal_.assign (n, 0.0f);
    wetL_.assign (n, 0.0f);
    wetR_.assign (n, 0.0f);
    dryL_.assign (n, 0.0f);
    dryR_.assign (n, 0.0f);

    input_.prepare (sampleRate_, maxBlockSize_);
    brain_.prepare (sampleRate_, maxBlockSize_);
    temporalA_.prepare (sampleRate_, maxBlockSize_);
    temporalB_.prepare (sampleRate_, maxBlockSize_);
    mutatorA_.prepare (sampleRate_, maxBlockSize_);
    mutatorB_.prepare (sampleRate_, maxBlockSize_);
    ampPrep_.prepare (sampleRate_, maxBlockSize_);
    spreader_.prepare (sampleRate_, maxBlockSize_);
    limiter_.prepare (sampleRate_);

    mixS_.prepare (sampleRate_, 15.0f, 1.0f);
    outS_.prepare (sampleRate_, 15.0f, 0.0f);
    warmSamples_ = std::max (1, int (std::lround (0.018 * sampleRate_)));
    fadeSamples_ = std::max (1, int (std::lround (0.020 * sampleRate_)));
    reset();
}

void GlitchKnightEngine::reset() noexcept
{
    input_.reset();
    brain_.reset();
    temporalA_.reset();
    temporalB_.reset();
    mutatorA_.reset();
    mutatorB_.reset();
    ampPrep_.reset();
    spreader_.reset();
    limiter_.reset();

    engageGain_ = 0.0f;
    instGain_ = 0.0f;
    activePath_ = 0;
    targetPath_ = 0;
    orderPhase_ = OrderPhase::Idle;
    orderCounter_ = 0;
    midiNote_ = -1;
    haveMidiNote_ = false;
    lastMidiNoteValue_ = -1;
    pitchBendNorm_ = 0.0f;

    inPeakDb_.store (-200.0f, std::memory_order_relaxed);
    outPeakDb_.store (-200.0f, std::memory_order_relaxed);
    rmsDb_.store (-200.0f, std::memory_order_relaxed);
    brainStrike_.store (0.0f, std::memory_order_relaxed);
    brainTail_.store (0.0f, std::memory_order_relaxed);
    brainEnv_.store (0.0f, std::memory_order_relaxed);
    siegeActive_.store (false, std::memory_order_relaxed);
    engaged_.store (true, std::memory_order_relaxed);
    inClip_.store (false, std::memory_order_relaxed);
    seamJump_.store (0.0f, std::memory_order_relaxed);
    seamCount_.store (0, std::memory_order_relaxed);
    channels_.store (0, std::memory_order_relaxed);
    activeMode_.store (0, std::memory_order_relaxed);
    lastMidiNote_.store (-1, std::memory_order_relaxed);
    haveMidiNoteAtomic_.store (false, std::memory_order_relaxed);
    pitchBendSemis_.store (0.0f, std::memory_order_relaxed);
    veilDropoutFrac_.store (0.0f, std::memory_order_relaxed);
    pitchConfidence_.store (0.0f, std::memory_order_relaxed);
    pitchPeriodMs_.store (0.0f, std::memory_order_relaxed);
    pitchLatencyMs_.store (0.0f, std::memory_order_relaxed);

    idleSeconds_ = 0.0;
    hibernating_.store (false, std::memory_order_relaxed);
    hibernatedFrames_.store (0, std::memory_order_relaxed);
    hibernationWakes_.store (0, std::memory_order_relaxed);
}

void GlitchKnightEngine::flushDspStates() noexcept
{
    // Flush every recursive tail and delay line so waking never resumes with
    // stale DC or residual loop energy.
    input_.reset();
    brain_.reset();
    temporalA_.reset();
    temporalB_.reset();
    mutatorA_.reset();
    mutatorB_.reset();
    ampPrep_.reset();
    spreader_.reset();
    limiter_.reset();
    std::fill (pathA_.begin(), pathA_.end(), 0.0f);
    std::fill (pathB_.begin(), pathB_.end(), 0.0f);
    std::fill (tempBuf_.begin(), tempBuf_.end(), 0.0f);
    std::fill (wetFinal_.begin(), wetFinal_.end(), 0.0f);
    std::fill (wetL_.begin(), wetL_.end(), 0.0f);
    std::fill (wetR_.begin(), wetR_.end(), 0.0f);
    std::fill (dryL_.begin(), dryL_.end(), 0.0f);
    std::fill (dryR_.begin(), dryR_.end(), 0.0f);
    std::fill (strike_.begin(), strike_.end(), 0.0f);
    std::fill (tail_.begin(), tail_.end(), 0.0f);
    std::fill (env_.begin(), env_.end(), 0.0f);
    instGain_ = 0.0f;
    orderPhase_ = OrderPhase::Idle;
    orderCounter_ = 0;
}

void GlitchKnightEngine::setTelemetryForSnapshot (float strike, float tail, float env,
                                                  int midiNote, bool haveNote) noexcept
{
    brainStrike_.store (juce::jlimit (0.0f, 1.0f, strike), std::memory_order_relaxed);
    brainTail_.store (juce::jlimit (0.0f, 1.0f, tail), std::memory_order_relaxed);
    brainEnv_.store (juce::jlimit (0.0f, 1.0f, env), std::memory_order_relaxed);
    lastMidiNote_.store (midiNote, std::memory_order_relaxed);
    haveMidiNoteAtomic_.store (haveNote, std::memory_order_relaxed);
}

void GlitchKnightEngine::resetPath (int path, int mode) noexcept
{
    if (path == 0)
    {
        temporalA_.reset();
        mutatorA_.setModeImmediate (mode);
    }
    else
    {
        temporalB_.reset();
        mutatorB_.setModeImmediate (mode);
    }
}

void GlitchKnightEngine::handleMidi (const juce::MidiMessage& msg,
                                     const ParameterSnapshot& p) noexcept
{
    const int channel = msg.getChannel();
    if (p.sys_midi_channel != 0 && channel != p.sys_midi_channel)
        return;

    if (msg.isNoteOn())
    {
        const int note = msg.getNoteNumber();
        const int lo = std::min (p.adv_midi_note_min, p.adv_midi_note_max);
        const int hi = std::max (p.adv_midi_note_min, p.adv_midi_note_max);
        if (note < lo || note > hi)
            return;

        lastMidiNoteValue_ = note;
        if (p.adv_midi_pitch_follow)
        {
            midiNote_ = note;
            haveMidiNote_ = true;
        }
        if (p.adv_brain_midi)
            brain_.noteOn();
    }
    else if (msg.isPitchWheel())
    {
        pitchBendNorm_ = (float (msg.getPitchWheelValue()) - 8192.0f) / 8192.0f;
    }
    // Note-off is deliberately ignored while pitch follow is on: the last
    // accepted note latches so the resonator/carrier keep the tonality.
}

void GlitchKnightEngine::processPath (int path, const float* in, float* out,
                                      int numSamples, const ParameterSnapshot& p,
                                      const MutatorMidiState& midi,
                                      double bpm) noexcept
{
    if (path == 0)
    {
        temporalA_.process (in, tempBuf_.data(), numSamples, p, env_.data(), bpm);
        mutatorA_.process (tempBuf_.data(), out, numSamples, p, midi,
                           instDepth_.data());
    }
    else
    {
        mutatorB_.process (in, tempBuf_.data(), numSamples, p, midi,
                           instDepth_.data());
        temporalB_.process (tempBuf_.data(), out, numSamples, p, env_.data(), bpm);
    }
}

void GlitchKnightEngine::processSegment (const float* const* input,
                                         float* const* output,
                                         int numChannels, int start, int numSamples,
                                         const ParameterSnapshot& p, double bpm,
                                         float& strikeMax, float& tailMax,
                                         float& envMax) noexcept
{
    const float* segIn[8] = {};
    float* segOut[8] = {};
    const int chCount = std::min (8, std::max (1, numChannels));
    for (int ch = 0; ch < chCount; ++ch)
    {
        segIn[ch] = input[ch] + start;
        segOut[ch] = output[ch] + start;
    }

    for (int i = 0; i < numSamples; ++i)
    {
        mono_[(size_t) i] = chCount == 1
            ? segIn[0][i] : 0.5f * (segIn[0][i] + segIn[1][i]);
    }

    input_.process (mono_.data(), clean_.data(), numSamples, p);
    brain_.process (clean_.data(), numSamples, p,
                    strike_.data(), tail_.data(), env_.data());

    // CORE_INSTINCT modulates only the Mutator depth, never the SIEGE buffer.
    const float instCoeff = float (std::exp (-1.0 / (sampleRate_ * 0.015)));
    const int instinct = std::min (2, std::max (0, p.core_instinct));
    for (int i = 0; i < numSamples; ++i)
    {
        const float target = instinct == 0 ? 1.0f
                           : instinct == 1 ? tail_[(size_t) i]
                                           : strike_[(size_t) i];
        instGain_ = instCoeff * instGain_ + (1.0f - instCoeff) * target;
        instDepth_[(size_t) i] = instGain_;
    }

    const int requested = std::min (1, std::max (0, p.adv_signal_order));
    if (orderPhase_ == OrderPhase::Idle && requested != activePath_)
    {
        targetPath_ = requested;
        resetPath (targetPath_, p.core_order);
        orderPhase_ = OrderPhase::Warm;
        orderCounter_ = 0;
    }

    MutatorMidiState midi;
    midi.note = midiNote_;
    midi.haveNote = haveMidiNote_;
    midi.bendSemis = pitchBendNorm_ * p.adv_pitchbend_range;
    midi.follow = p.adv_midi_pitch_follow;
    midi.noteMin = p.adv_midi_note_min;
    midi.noteMax = p.adv_midi_note_max;

    float* pathBufs[2] = { pathA_.data(), pathB_.data() };
    float* oldBuf = pathBufs[activePath_];
    processPath (activePath_, clean_.data(), oldBuf, numSamples, p, midi, bpm);

    float* newBuf = nullptr;
    if (orderPhase_ != OrderPhase::Idle)
    {
        newBuf = pathBufs[targetPath_];
        processPath (targetPath_, clean_.data(), newBuf, numSamples, p, midi, bpm);
    }

    float* currentBuf = oldBuf;
    for (int i = 0; i < numSamples; ++i)
    {
        float wet = currentBuf[i];
        if (orderPhase_ == OrderPhase::Warm)
        {
            ++orderCounter_;
            if (orderCounter_ >= warmSamples_)
            {
                orderPhase_ = OrderPhase::Fade;
                orderCounter_ = 0;
            }
        }
        else if (orderPhase_ == OrderPhase::Fade)
        {
            const float t = float (orderCounter_ + 1) / float (fadeSamples_);
            wet = (1.0f - t) * oldBuf[i] + t * newBuf[i];
            ++orderCounter_;
            if (orderCounter_ >= fadeSamples_)
            {
                activePath_ = targetPath_;
                orderPhase_ = OrderPhase::Idle;
                orderCounter_ = 0;
                currentBuf = newBuf;
            }
        }
        wetFinal_[(size_t) i] = wet;
    }

    ampPrep_.process (wetFinal_.data(), clean_.data(), strike_.data(),
                      numSamples, p);
    spreader_.process (wetFinal_.data(), wetL_.data(), wetR_.data(),
                       numSamples, p.adv_stereo_spread / 100.0f);

    mixS_.setTarget (p.sys_mix / 100.0f);
    outS_.setTarget (p.sys_output_db);
    const float engageStep = float (1.0 / (0.008 * sampleRate_));

    // Phase-matched SYS_MIX dry branch: the dry signal runs through an
    // identical half-band IIR oversampler so a 50/50 blend does not comb.
    const bool needDry = (mixS_.current() < 0.999f || p.sys_mix < 99.999f)
                         && ampPrep_.isPreSatActive();
    if (needDry)
    {
        for (int i = 0; i < numSamples; ++i)
        {
            dryL_[(size_t) i] = segIn[0][i];
            if (chCount > 1)
                dryR_[(size_t) i] = segIn[1][i];
        }
        ampPrep_.alignDry (dryL_.data(), chCount > 1 ? dryR_.data() : nullptr,
                           numSamples);
    }

    for (int i = 0; i < numSamples; ++i)
    {
        if (p.core_engage)
            engageGain_ = std::min (1.0f, engageGain_ + engageStep);
        else
            engageGain_ = std::max (0.0f, engageGain_ - engageStep);

        const float mix = clamp01 (mixS_.next());
        const float outGain = dbToGain (outS_.next());

        for (int ch = 0; ch < chCount; ++ch)
        {
            const float rawDry = segIn[ch][i];
            const float dry = needDry
                ? (ch == 0 ? dryL_[(size_t) i] : dryR_[(size_t) i]) : rawDry;
            const float wet = ch == 0 ? wetL_[(size_t) i] : wetR_[(size_t) i];
            const float processed = (dry * (1.0f - mix) + wet * mix) * outGain;
            segOut[ch][i] = rawDry + engageGain_ * (processed - rawDry);
        }

        strikeMax = std::max (strikeMax, strike_[(size_t) i]);
        tailMax = std::max (tailMax, tail_[(size_t) i]);
        envMax = std::max (envMax, env_[(size_t) i]);
    }

    for (int ch = 0; ch < chCount; ++ch)
        limiter_.process (segOut[ch], numSamples);
}

void GlitchKnightEngine::processBlock (const float* const* input,
                                       float* const* output,
                                       int numChannels, int numSamples,
                                       const ParameterSnapshot& params,
                                       double bpm,
                                       const juce::MidiBuffer* midi) noexcept
{
    juce::ScopedNoDenormals noDenormals;
    if (numChannels <= 0 || numSamples <= 0)
        return;
    numSamples = std::min (numSamples, maxBlockSize_);

    float inPeak = 0.0f;
    double inSumSq = 0.0;
    bool clip = false;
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
        rmsDb_.store (gainToDb ((float) std::sqrt (inSumSq
                                  / (double (numChannels * numSamples)) + 1.0e-24)),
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
        activeMode_.store (std::min (4, std::max (0, params.core_order)),
                           std::memory_order_relaxed);
        veilDropoutFrac_.store (0.0f, std::memory_order_relaxed);
        hibernating_.store (false, std::memory_order_relaxed);
        idleSeconds_ = 0.0;
        return;
    }

    std::array<MidiEvent, 256> midiEvents;
    int numMidi = 0;
    if (midi != nullptr)
    {
        for (const auto meta : *midi)
        {
            if (numMidi >= int (midiEvents.size()))
                break;
            midiEvents[(size_t) numMidi].sample =
                std::min (numSamples - 1, std::max (0, meta.samplePosition));
            midiEvents[(size_t) numMidi].message = meta.getMessage();
            ++numMidi;
        }
    }

    const float silenceIn = dbToGain (-96.0f);
    const float silenceOut = dbToGain (-100.0f);
    const bool inputActive = inPeak > silenceIn;
    const bool midiActive = numMidi > 0;
    const bool siegeHeld = params.core_siege
                           || siegeActive_.load (std::memory_order_relaxed);

    if (hibernating_.load (std::memory_order_relaxed))
    {
        if (! inputActive && ! midiActive && ! siegeHeld)
        {
            for (int ch = 0; ch < numChannels; ++ch)
                std::fill (output[ch], output[ch] + numSamples, 0.0f);
            inPeakDb_.store (gainToDb (inPeak), std::memory_order_relaxed);
            outPeakDb_.store (-200.0f, std::memory_order_relaxed);
            rmsDb_.store (-200.0f, std::memory_order_relaxed);
            brainStrike_.store (0.0f, std::memory_order_relaxed);
            brainTail_.store (0.0f, std::memory_order_relaxed);
            brainEnv_.store (0.0f, std::memory_order_relaxed);
            siegeActive_.store (false, std::memory_order_relaxed);
            engaged_.store (true, std::memory_order_relaxed);
            inClip_.store (false, std::memory_order_relaxed);
            channels_.store (numChannels, std::memory_order_relaxed);
            hibernatedFrames_.fetch_add (numSamples, std::memory_order_relaxed);
            return;
        }

        // Instant wake: no fade, no sample delay. The block containing the
        // first transient is processed in full.
        hibernating_.store (false, std::memory_order_relaxed);
        hibernationWakes_.fetch_add (1, std::memory_order_relaxed);
        idleSeconds_ = 0.0;
    }

    float strikeMax = 0.0f, tailMax = 0.0f, envMax = 0.0f;
    int pos = 0;
    int ev = 0;
    while (pos < numSamples)
    {
        while (ev < numMidi && midiEvents[(size_t) ev].sample <= pos)
        {
            handleMidi (midiEvents[(size_t) ev].message, params);
            ++ev;
        }

        int next = numSamples;
        if (ev < numMidi)
            next = std::min (next, std::max (pos + 1,
                                             midiEvents[(size_t) ev].sample));

        processSegment (input, output, numChannels, pos, next - pos,
                        params, bpm, strikeMax, tailMax, envMax);
        pos = next;
    }

    float outPeak = 0.0f;
    double outSumSq = 0.0;
    for (int ch = 0; ch < numChannels; ++ch)
    {
        for (int i = 0; i < numSamples; ++i)
        {
            const float y = output[ch][i];
            outPeak = std::max (outPeak, std::abs (y));
            outSumSq += double (y) * double (y);
        }
    }

    if (hibernationEnabled_.load (std::memory_order_relaxed)
        && ! siegeHeld && ! inputActive && ! midiActive
        && outPeak <= silenceOut && ! params.core_siege)
    {
        idleSeconds_ += (double) numSamples / sampleRate_;
        if (idleSeconds_ >= 2.0)
        {
            flushDspStates();
            hibernating_.store (true, std::memory_order_relaxed);
        }
    }
    else
    {
        idleSeconds_ = 0.0;
    }

    const TemporalCore& activeTemporal = activePath_ == 0 ? temporalA_ : temporalB_;
    inPeakDb_.store (gainToDb (inPeak), std::memory_order_relaxed);
    outPeakDb_.store (gainToDb (outPeak), std::memory_order_relaxed);
    rmsDb_.store (gainToDb ((float) std::sqrt (outSumSq
                              / (double (numChannels * numSamples)) + 1.0e-24)),
                  std::memory_order_relaxed);
    brainStrike_.store (strikeMax, std::memory_order_relaxed);
    brainTail_.store (tailMax, std::memory_order_relaxed);
    brainEnv_.store (envMax, std::memory_order_relaxed);
    siegeActive_.store (activeTemporal.isSiegeActive(), std::memory_order_relaxed);
    engaged_.store (engageGain_ > 0.0001f, std::memory_order_relaxed);
    inClip_.store (clip, std::memory_order_relaxed);
    seamJump_.store (activeTemporal.getMaxSeamJump(), std::memory_order_relaxed);
    seamCount_.store (activeTemporal.getSeamCount(), std::memory_order_relaxed);
    channels_.store (numChannels, std::memory_order_relaxed);
    activeMode_.store (activePath_ == 0 ? mutatorA_.getActiveMode()
                                        : mutatorB_.getActiveMode(),
                       std::memory_order_relaxed);
    lastMidiNote_.store (lastMidiNoteValue_, std::memory_order_relaxed);
    haveMidiNoteAtomic_.store (haveMidiNote_, std::memory_order_relaxed);
    pitchBendSemis_.store (pitchBendNorm_ * params.adv_pitchbend_range,
                           std::memory_order_relaxed);
    veilDropoutFrac_.store (activePath_ == 0 ? mutatorA_.getDropoutFraction()
                                             : mutatorB_.getDropoutFraction(),
                            std::memory_order_relaxed);
    pitchConfidence_.store (activePath_ == 0 ? mutatorA_.getPitchConfidence()
                                             : mutatorB_.getPitchConfidence(),
                            std::memory_order_relaxed);
    pitchPeriodMs_.store (activePath_ == 0 ? mutatorA_.getPitchPeriodMs()
                                           : mutatorB_.getPitchPeriodMs(),
                          std::memory_order_relaxed);
    pitchLatencyMs_.store (activePath_ == 0 ? mutatorA_.getPitchLatencyMs()
                                            : mutatorB_.getPitchLatencyMs(),
                           std::memory_order_relaxed);
}
} // namespace gk
