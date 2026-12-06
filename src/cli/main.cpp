#include <juce_audio_formats/juce_audio_formats.h>
#include <juce_core/juce_core.h>
#include <chrono>
#include <cmath>
#include <iostream>
#include <map>
#include <string>
#include <vector>
#include <algorithm>

#include "glitch_knight_engine.h"

namespace
{
struct Event
{
    double seconds = 0.0;
    std::string id;
    float value = 0.0f;
};

struct MidiEv
{
    double seconds = 0.0;
    juce::MidiMessage message;
};

struct Options
{
    juce::String inPath;
    juce::String outPath;
    juce::String jsonPath;
    juce::String telemetryPath;
    double sampleRate = 44100.0;
    double bpm = 120.0;
    int blockSize = 512;
    double tailSeconds = 0.0;
    bool haveSr = false;
    std::map<std::string, float> params;
    std::vector<Event> events;
    std::vector<MidiEv> midi;
    bool haveSweep = false;
    bool hibernation = true;
    std::string sweepId;
    float sweepA = 0.0f, sweepB = 1.0f;
};

int parseNoteValue (juce::String s)
{
    s = s.trim();
    if (s.containsOnly ("0123456789"))
        return juce::jlimit (0, 127, s.getIntValue());

    if (s.isEmpty())
        return 60;
    const juce::juce_wchar c = juce::CharacterFunctions::toUpperCase (s[0]);
    int semis = 0;
    switch (c)
    {
        case 'C': semis = 0; break;
        case 'D': semis = 2; break;
        case 'E': semis = 4; break;
        case 'F': semis = 5; break;
        case 'G': semis = 7; break;
        case 'A': semis = 9; break;
        case 'B': semis = 11; break;
        default: return juce::jlimit (0, 127, s.getIntValue());
    }
    int pos = 1;
    if (pos < s.length() && (s[pos] == '#' || s[pos] == 'b'))
    {
        semis += s[pos] == '#' ? 1 : -1;
        ++pos;
    }
    const int octave = s.substring (pos).getIntValue();
    return juce::jlimit (0, 127, (octave + 1) * 12 + semis);
}

float peakOf (const juce::AudioBuffer<float>& b, int start, int num)
{
    float p = 0.0f;
    for (int ch = 0; ch < b.getNumChannels(); ++ch)
        p = juce::jmax (p, b.getMagnitude (ch, start, num));
    return p;
}

float rmsOf (const juce::AudioBuffer<float>& b, int start, int num)
{
    double s = 0.0;
    for (int ch = 0; ch < b.getNumChannels(); ++ch)
    {
        const auto r = (double) b.getRMSLevel (ch, start, num);
        s += r * r;
    }
    return b.getNumChannels() > 0 ? (float) std::sqrt (s / (double) b.getNumChannels()) : 0.0f;
}

float toDb (float v)
{
    return v > 1.0e-12f ? 20.0f * std::log10 (v) : -200.0f;
}

void setSnapshotValue (gk::ParameterSnapshot& s, const std::string& id, float v)
{
    const bool b = v > 0.5f;
    const int i = (int) std::lround (v);
    if      (id == "CORE_WRATH") s.core_wrath = v;
    else if (id == "CORE_DISCORD") s.core_discord = v;
    else if (id == "CORE_CLEAVE") s.core_cleave_ms = v;
    else if (id == "CORE_DECAY") s.core_decay = v;
    else if (id == "CORE_PURGE") s.core_purge = v;
    else if (id == "CORE_INSTINCT") s.core_instinct = i;
    else if (id == "CORE_ORDER") s.core_order = i;
    else if (id == "CORE_ENGAGE") s.core_engage = b;
    else if (id == "CORE_SIEGE") s.core_siege = b;
    else if (id == "SYS_MIX") s.sys_mix = v;
    else if (id == "SYS_OUTPUT") s.sys_output_db = v;
    else if (id == "SYS_MIDI_CHANNEL") s.sys_midi_channel = i;
    else if (id == "ADV_INPUT_TRIM") s.adv_input_trim_db = v;
    else if (id == "ADV_GATE_ENABLE") s.adv_gate_enable = b;
    else if (id == "ADV_GATE_THRESHOLD") s.adv_gate_threshold_db = v;
    else if (id == "ADV_GATE_RELEASE") s.adv_gate_release_ms = v;
    else if (id == "ADV_BRAIN_SENS") s.adv_brain_sens = v;
    else if (id == "ADV_BRAIN_ATTACK") s.adv_brain_attack_ms = v;
    else if (id == "ADV_BRAIN_RELEASE") s.adv_brain_release_ms = v;
    else if (id == "ADV_BRAIN_BPF_LO") s.adv_brain_bpf_lo = v;
    else if (id == "ADV_BRAIN_BPF_HI") s.adv_brain_bpf_hi = v;
    else if (id == "ADV_BRAIN_MIDI") s.adv_brain_midi = b;
    else if (id == "ADV_SIEGE_LATCH") s.adv_siege_latch = b;
    else if (id == "ADV_BPM_SYNC") s.adv_bpm_sync = b;
    else if (id == "ADV_CLEAVE_DIV") s.adv_cleave_div = i;
    else if (id == "ADV_XFADE_MS") s.adv_xfade_ms = v;
    else if (id == "ADV_ZC_SNAP") s.adv_zc_snap = b;
    else if (id == "ADV_DRIFT_SHAPE") s.adv_drift_shape = i;
    else if (id == "ADV_THRU_DUCK") s.adv_thru_duck = v;
    else if (id == "ADV_TEMPORAL_FB") s.adv_temporal_fb = v;
    else if (id == "ADV_DRIFT_CENTS") s.adv_drift_cents = v;
    else if (id == "ADV_PITCH_MIX") s.adv_pitch_mix = v;
    else if (id == "ADV_PITCH_SMOOTH") s.adv_pitch_smooth = b;
    else if (id == "ADV_PITCH_MICRO") s.adv_pitch_micro = v;
    else if (id == "ADV_COMB_DELAY") s.adv_comb_delay_ms = v;
    else if (id == "ADV_COMB_FEEDBACK") s.adv_comb_feedback = v;
    else if (id == "ADV_RING_FS_MORPH") s.adv_ring_fs_morph = v;
    else if (id == "ADV_BIT_DEPTH") s.adv_bit_depth = i;
    else if (id == "ADV_SR_REDUCE") s.adv_sr_reduce = v;
    else if (id == "ADV_CRUSH_MIX") s.adv_crush_mix = v;
    else if (id == "ADV_MIDI_PITCH_FOLLOW") s.adv_midi_pitch_follow = b;
    else if (id == "ADV_HPF_MANUAL") s.adv_hpf_manual_hz = v;
    else if (id == "ADV_LPF_MANUAL") s.adv_lpf_manual_hz = v;
    else if (id == "ADV_MID_FREQ") s.adv_mid_freq_hz = v;
    else if (id == "ADV_MID_GAIN") s.adv_mid_gain_db = v;
    else if (id == "ADV_PICK_BLEND") s.adv_pick_blend = v;
    else if (id == "ADV_PRE_SAT_DRIVE") s.adv_pre_sat_drive = v;
    else if (id == "ADV_PURGE_LINK") s.adv_purge_link = b;
    else if (id == "ADV_SIGNAL_ORDER") s.adv_signal_order = i;
    else if (id == "ADV_STEREO_SPREAD") s.adv_stereo_spread = v;
    else if (id == "ADV_MIDI_NOTE_MIN") s.adv_midi_note_min = i;
    else if (id == "ADV_MIDI_NOTE_MAX") s.adv_midi_note_max = i;
    else if (id == "ADV_PITCHBEND_RANGE") s.adv_pitchbend_range = v;
}

bool parseArgs (int argc, char** argv, Options& o)
{
    for (int i = 1; i < argc; ++i)
    {
        const juce::String a (argv[i]);
        auto next = [&] (const char* name) -> juce::String
        {
            if (i + 1 >= argc)
            {
                std::cerr << "missing value for " << name << "\n";
                return {};
            }
            return juce::String (argv[++i]);
        };

        if (a == "--in") o.inPath = next ("--in");
        else if (a == "--out") o.outPath = next ("--out");
        else if (a == "--json-metrics") o.jsonPath = next ("--json-metrics");
        else if (a == "--dump-telemetry") o.telemetryPath = next ("--dump-telemetry");
        else if (a == "--sr") { o.sampleRate = next ("--sr").getDoubleValue(); o.haveSr = true; }
        else if (a == "--bpm") o.bpm = next ("--bpm").getDoubleValue();
        else if (a == "--block-size") o.blockSize = next ("--block-size").getIntValue();
        else if (a == "--tail") o.tailSeconds = next ("--tail").getDoubleValue();
        else if (a == "--param")
        {
            auto kv = next ("--param");
            const int idx = kv.indexOfChar ('=');
            if (idx <= 0) { std::cerr << "bad --param\n"; return false; }
            o.params[kv.substring (0, idx).toStdString()] = kv.substring (idx + 1).getFloatValue();
        }
        else if (a == "--event")
        {
            auto spec = next ("--event");
            const int colon = spec.indexOfChar (':');
            const int eq = spec.indexOfChar ('=');
            if (colon <= 0 || eq <= colon) { std::cerr << "bad --event\n"; return false; }
            Event e;
            e.seconds = spec.substring (0, colon).getDoubleValue();
            e.id = spec.substring (colon + 1, eq).toStdString();
            e.value = spec.substring (eq + 1).getFloatValue();
            o.events.push_back (e);
        }
        else if (a == "--sweep")
        {
            auto spec = next ("--sweep");
            const int eq = spec.indexOfChar ('=');
            const int colon = spec.indexOfChar (':');
            if (eq <= 0 || colon <= eq) { std::cerr << "bad --sweep\n"; return false; }
            o.sweepId = spec.substring (0, eq).toStdString();
            o.sweepA = spec.substring (eq + 1, colon).getFloatValue();
            o.sweepB = spec.substring (colon + 1).getFloatValue();
            o.haveSweep = true;
        }
        else if (a == "--midi-note")
        {
            auto spec = next ("--midi-note");
            auto tok = juce::StringArray::fromTokens (spec, ":", "");
            if (tok.size() < 4) { std::cerr << "bad --midi-note\n"; return false; }
            const double sec = tok[0].getDoubleValue();
            const int note = parseNoteValue (tok[1]);
            const int vel = juce::jlimit (1, 127, tok[2].getIntValue());
            double dur = tok[3].getDoubleValue();
            if (dur <= 0.0) dur = 0.5;
            const int ch = tok.size() > 4 ? juce::jlimit (1, 16, tok[4].getIntValue()) : 1;
            MidiEv on, off;
            on.seconds = sec;
            on.message = juce::MidiMessage::noteOn (ch, note, (juce::uint8) vel);
            off.seconds = sec + dur;
            off.message = juce::MidiMessage::noteOff (ch, note, (juce::uint8) 0);
            o.midi.push_back (on);
            o.midi.push_back (off);
        }
        else if (a == "--midi-cc")
        {
            auto spec = next ("--midi-cc");
            auto tok = juce::StringArray::fromTokens (spec, ":", "");
            if (tok.size() < 3) { std::cerr << "bad --midi-cc\n"; return false; }
            const int ch = tok.size() > 3 ? juce::jlimit (1, 16, tok[3].getIntValue()) : 1;
            MidiEv e;
            e.seconds = tok[0].getDoubleValue();
            e.message = juce::MidiMessage::controllerEvent (
                ch, juce::jlimit (0, 127, tok[1].getIntValue()),
                juce::jlimit (0, 127, tok[2].getIntValue()));
            o.midi.push_back (e);
        }
        else if (a == "--pitchbend")
        {
            auto spec = next ("--pitchbend");
            auto tok = juce::StringArray::fromTokens (spec, ":", "");
            if (tok.size() < 2) { std::cerr << "bad --pitchbend\n"; return false; }
            const int ch = tok.size() > 2 ? juce::jlimit (1, 16, tok[2].getIntValue()) : 1;
            MidiEv e;
            e.seconds = tok[0].getDoubleValue();
            e.message = juce::MidiMessage::pitchWheel (
                ch, juce::jlimit (0, 16383, tok[1].getIntValue()));
            o.midi.push_back (e);
        }
        else if (a == "--no-hibernation") o.hibernation = false;
        else if (a == "--help" || a == "-h")
        {
            std::cout << "gk_cli --in in.wav --out out.wav [--json-metrics m.json]\n"
                         "       [--sr Hz] [--bpm BPM] [--block-size N] [--tail sec]\n"
                         "       [--param ID=VAL ...] [--sweep ID=A:B]\n"
                         "       [--event sec:ID=VAL ...] [--dump-telemetry t.json]\n"
                         "       [--midi-note sec:note:vel:dur[:ch] ...]\n"
                         "       [--midi-cc sec:cc:value[:ch] ...]\n"
                         "       [--pitchbend sec:value[:ch] ...]\n";
            return false;
        }
        else
        {
            std::cerr << "unknown arg: " << a << "\n";
            return false;
        }
    }
    return o.inPath.isNotEmpty() && o.outPath.isNotEmpty();
}
} // namespace

int main (int argc, char** argv)
{
    Options o;
    if (! parseArgs (argc, argv, o))
        return 2;

    std::stable_sort (o.events.begin(), o.events.end(),
                      [] (const Event& a, const Event& b) { return a.seconds < b.seconds; });
    std::stable_sort (o.midi.begin(), o.midi.end(),
                      [] (const MidiEv& a, const MidiEv& b) { return a.seconds < b.seconds; });

    juce::AudioFormatManager formats;
    formats.registerBasicFormats();

    auto inFile = juce::File::getCurrentWorkingDirectory().getChildFile (o.inPath);
    std::unique_ptr<juce::AudioFormatReader> reader (formats.createReaderFor (inFile));
    if (reader == nullptr)
    {
        std::cerr << "cannot read input: " << inFile.getFullPathName() << "\n";
        return 3;
    }

    const int channels = (int) reader->numChannels;
    const int inFrames = (int) reader->lengthInSamples;
    const double sr = o.haveSr ? o.sampleRate : reader->sampleRate;
    const int blockSize = juce::jmax (16, o.blockSize);
    const int tailFrames = juce::jmax (0, (int) std::lround (o.tailSeconds * sr));
    const int totalFrames = inFrames + tailFrames;

    juce::AudioBuffer<float> original (channels, totalFrames);
    original.clear();
    reader->read (&original, 0, inFrames, 0, true, true);

    juce::AudioBuffer<float> buffer (original);
    gk::ParameterSnapshot snapshot;
    for (const auto& kv : o.params)
        setSnapshotValue (snapshot, kv.first, kv.second);

    gk::GlitchKnightEngine engine;
    engine.prepare (sr, blockSize);
    engine.setHibernationEnabled (o.hibernation);

    float strikeMax = 0.0f, tailMax = 0.0f, envMax = 0.0f;
    long long siegeFrames = 0;
    bool inputClip = false;
    int eventsApplied = 0;
    std::vector<double> telemTime;
    std::vector<float> telemStrike, telemTail, telemEnv;
    std::vector<int> telemSiege;
    std::vector<float> telemSeam;
    std::vector<int> telemWraps;

    const auto t0 = std::chrono::steady_clock::now();
    int pos = 0;
    size_t ev = 0;
    size_t me = 0;
    juce::MidiBuffer blockMidi;
    while (pos < totalFrames)
    {
        auto sampleOf = [&] (const Event& e)
        { return juce::jlimit (0, totalFrames, (int) std::lround (e.seconds * sr)); };

        while (ev < o.events.size() && sampleOf (o.events[ev]) <= pos)
        {
            setSnapshotValue (snapshot, o.events[ev].id, o.events[ev].value);
            ++ev;
            ++eventsApplied;
        }

        int next = juce::jmin (totalFrames, pos + blockSize);
        if (ev < o.events.size())
        {
            const int es = sampleOf (o.events[ev]);
            if (es > pos && es < next)
                next = es;
        }
        const int n = next - pos;

        if (o.haveSweep && totalFrames > 0)
        {
            const float t = (float) pos / (float) juce::jmax (1, totalFrames - 1);
            setSnapshotValue (snapshot, o.sweepId, o.sweepA + (o.sweepB - o.sweepA) * t);
        }

        blockMidi.clear();
        while (me < o.midi.size())
        {
            const int ms = juce::jlimit (0, totalFrames,
                (int) std::lround (o.midi[me].seconds * sr));
            if (ms < pos) { ++me; continue; }
            if (ms >= next) break;
            blockMidi.addEvent (o.midi[me].message,
                                juce::jlimit (0, juce::jmax (0, n - 1), ms - pos));
            ++me;
        }

        float* ptrs[2] = { buffer.getWritePointer (0, pos),
                           channels > 1 ? buffer.getWritePointer (1, pos) : nullptr };
        const float* cptrs[2] = { buffer.getReadPointer (0, pos),
                                  channels > 1 ? buffer.getReadPointer (1, pos) : nullptr };
        engine.processBlock (cptrs, ptrs, juce::jmin (channels, 2), n, snapshot,
                             o.bpm, &blockMidi);

        strikeMax = juce::jmax (strikeMax, engine.getBrainStrike());
        tailMax = juce::jmax (tailMax, engine.getBrainTail());
        envMax = juce::jmax (envMax, engine.getBrainEnv());
        if (engine.isSiegeActive()) siegeFrames += n;
        inputClip = inputClip || engine.getInputClip();
        telemTime.push_back ((double) pos / sr);
        telemStrike.push_back (engine.getBrainStrike());
        telemTail.push_back (engine.getBrainTail());
        telemEnv.push_back (engine.getBrainEnv());
        telemSiege.push_back (engine.isSiegeActive() ? 1 : 0);
        telemSeam.push_back (engine.getSeamJump());
        telemWraps.push_back (engine.getSeamCount());
        pos = next;
    }
    const auto t1 = std::chrono::steady_clock::now();
    const double elapsed = std::chrono::duration<double> (t1 - t0).count();

    float maxDiff = 0.0f;
    int nonFinite = 0;
    for (int ch = 0; ch < channels; ++ch)
    {
        const auto* a = original.getReadPointer (ch);
        const auto* b = buffer.getReadPointer (ch);
        for (int n = 0; n < inFrames; ++n)
        {
            const float d = std::abs (a[n] - b[n]);
            if (d > maxDiff) maxDiff = d;
            if (! std::isfinite (b[n])) ++nonFinite;
        }
    }

    auto outFile = juce::File::getCurrentWorkingDirectory().getChildFile (o.outPath);
    outFile.deleteFile();
    std::unique_ptr<juce::FileOutputStream> stream (outFile.createOutputStream());
    if (stream == nullptr)
    {
        std::cerr << "cannot open output: " << outFile.getFullPathName() << "\n";
        return 4;
    }

    juce::WavAudioFormat wav;
    std::unique_ptr<juce::AudioFormatWriter> writer (
        wav.createWriterFor (stream.release(), sr, (unsigned int) channels, 24, {}, 0));
    if (writer == nullptr)
    {
        std::cerr << "cannot create wav writer\n";
        return 5;
    }
    writer->writeFromAudioSampleBuffer (buffer, 0, totalFrames);
    writer.reset();

    const float inPeak = peakOf (original, 0, inFrames);
    const float inRms = rmsOf (original, 0, inFrames);
    const float outPeak = peakOf (buffer, 0, inFrames);
    const float outRms = rmsOf (buffer, 0, inFrames);
    const double duration = (double) inFrames / sr;
    const double rtf = duration > 0.0 ? elapsed / duration : 0.0;

    juce::DynamicObject::Ptr m (new juce::DynamicObject());
    m->setProperty ("input", o.inPath);
    m->setProperty ("output", o.outPath);
    m->setProperty ("sample_rate", sr);
    m->setProperty ("bpm", o.bpm);
    m->setProperty ("channels", channels);
    m->setProperty ("frames", totalFrames);
    m->setProperty ("input_frames", inFrames);
    m->setProperty ("block_size", blockSize);
    m->setProperty ("duration_s", duration);
    m->setProperty ("input_peak_dbfs", toDb (inPeak));
    m->setProperty ("input_rms_dbfs", toDb (inRms));
    m->setProperty ("output_peak_dbfs", toDb (outPeak));
    m->setProperty ("output_rms_dbfs", toDb (outRms));
    m->setProperty ("max_abs_diff", maxDiff);
    m->setProperty ("null_test_pass", maxDiff == 0.0f);
    m->setProperty ("non_finite_samples", nonFinite);
    m->setProperty ("input_clip", inputClip);
    m->setProperty ("elapsed_s", elapsed);
    m->setProperty ("rtf", rtf);
    m->setProperty ("tail_seconds", o.tailSeconds);
    m->setProperty ("sweep_applied", o.haveSweep);
    m->setProperty ("events_applied", eventsApplied);
    m->setProperty ("midi_events", (int) o.midi.size());
    m->setProperty ("active_mode", engine.getActiveMode());
    m->setProperty ("midi_note", engine.getLastMidiNote());
    m->setProperty ("midi_have_note", engine.getHaveMidiNote());
    m->setProperty ("pitchbend_semis", engine.getPitchBendSemis());
    m->setProperty ("veil_dropout_frac", engine.getVeilDropoutFraction());
    m->setProperty ("pitch_confidence", engine.getPitchConfidence());
    m->setProperty ("pitch_period_ms", engine.getPitchPeriodMs());
    m->setProperty ("pitch_latency_ms", engine.getPitchLatencyMs());
    m->setProperty ("order_switching", engine.isOrderSwitching());
    m->setProperty ("brain_strike_max", strikeMax);
    m->setProperty ("brain_tail_max", tailMax);
    m->setProperty ("brain_env_max", envMax);
    m->setProperty ("siege_active_frac", duration > 0.0
                    ? (double) siegeFrames / (double) (totalFrames) : 0.0);
    m->setProperty ("hibernation_enabled", o.hibernation);
    m->setProperty ("hibernated_frames", (double) engine.getHibernatedFrames());
    m->setProperty ("hibernation_wakes", engine.getHibernationWakes());

    const auto json = juce::JSON::toString (juce::var (m.get()), true);
    if (o.jsonPath.isNotEmpty())
        juce::File::getCurrentWorkingDirectory().getChildFile (o.jsonPath).replaceWithText (json);
    if (o.telemetryPath.isNotEmpty())
    {
        juce::DynamicObject::Ptr t (new juce::DynamicObject());
        juce::Array<juce::var> times, strikes, tails, envs, sieges, seams, wraps;
        for (size_t k = 0; k < telemTime.size(); ++k)
        {
            times.add (telemTime[k]);
            strikes.add (telemStrike[k]);
            tails.add (telemTail[k]);
            envs.add (telemEnv[k]);
            sieges.add (telemSiege[k]);
            seams.add (telemSeam[k]);
            wraps.add (telemWraps[k]);
        }
        t->setProperty ("block_size", blockSize);
        t->setProperty ("sample_rate", sr);
        t->setProperty ("time", juce::var (times));
        t->setProperty ("strike", juce::var (strikes));
        t->setProperty ("tail", juce::var (tails));
        t->setProperty ("envelope", juce::var (envs));
        t->setProperty ("siege", juce::var (sieges));
        t->setProperty ("seam_jump", juce::var (seams));
        t->setProperty ("wraps", juce::var (wraps));
        juce::File::getCurrentWorkingDirectory().getChildFile (o.telemetryPath)
            .replaceWithText (juce::JSON::toString (juce::var (t.get()), true));
    }
    std::cout << json << std::endl;
    return 0;
}
