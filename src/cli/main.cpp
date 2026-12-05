#include <juce_audio_formats/juce_audio_formats.h>
#include <juce_core/juce_core.h>
#include <chrono>
#include <cmath>
#include <iostream>
#include <map>
#include <string>

#include "glitch_knight_engine.h"

namespace
{
struct Options
{
    juce::String inPath;
    juce::String outPath;
    juce::String jsonPath;
    double sampleRate = 44100.0;
    int blockSize = 512;
    double tailSeconds = 0.0;
    bool haveSr = false;
    std::map<std::string, float> params;
    bool haveSweep = false;
    std::string sweepId;
    float sweepA = 0.0f, sweepB = 1.0f;
};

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
        s += (double) b.getRMSLevel (ch, start, num) * (double) b.getRMSLevel (ch, start, num);
    return b.getNumChannels() > 0
               ? (float) std::sqrt (s / (double) b.getNumChannels()) : 0.0f;
}

float toDb (float v)
{
    return v > 1.0e-12f ? 20.0f * std::log10 (v) : -200.0f;
}

void setSnapshotValue (gk::ParameterSnapshot& s, const std::string& id, float v)
{
    if      (id == "CORE_WRATH")    s.core_wrath = v;
    else if (id == "CORE_DISCORD")  s.core_discord = v;
    else if (id == "CORE_CLEAVE")   s.core_cleave_ms = v;
    else if (id == "CORE_DECAY")    s.core_decay = v;
    else if (id == "CORE_PURGE")    s.core_purge = v;
    else if (id == "CORE_INSTINCT") s.core_instinct = (int) std::lround (v);
    else if (id == "CORE_ORDER")    s.core_order = (int) std::lround (v);
    else if (id == "CORE_ENGAGE")   s.core_engage = v > 0.5f;
    else if (id == "CORE_SIEGE")    s.core_siege = v > 0.5f;
    else if (id == "SYS_MIX")       s.sys_mix = v;
    else if (id == "SYS_OUTPUT")    s.sys_output_db = v;
    else if (id == "SYS_MIDI_CHANNEL") s.sys_midi_channel = (int) std::lround (v);
    else if (id == "ADV_INPUT_TRIM") s.adv_input_trim_db = v;
    else if (id == "ADV_GATE_THRESHOLD") s.adv_gate_threshold_db = v;
    else if (id == "ADV_BRAIN_SENS") s.adv_brain_sens = v;
    else if (id == "ADV_BRAIN_ATTACK") s.adv_brain_attack_ms = v;
    else if (id == "ADV_BRAIN_RELEASE") s.adv_brain_release_ms = v;
    else if (id == "ADV_XFADE_MS") s.adv_xfade_ms = v;
    else if (id == "ADV_TEMPORAL_FB") s.adv_temporal_fb = v;
    else if (id == "ADV_PITCH_MIX") s.adv_pitch_mix = v;
    else if (id == "ADV_PITCH_MICRO") s.adv_pitch_micro = v;
    else if (id == "ADV_COMB_DELAY") s.adv_comb_delay_ms = v;
    else if (id == "ADV_COMB_FEEDBACK") s.adv_comb_feedback = v;
    else if (id == "ADV_RING_FS_MORPH") s.adv_ring_fs_morph = v;
    else if (id == "ADV_BIT_DEPTH") s.adv_bit_depth = (int) std::lround (v);
    else if (id == "ADV_SR_REDUCE") s.adv_sr_reduce = v;
    else if (id == "ADV_CRUSH_MIX") s.adv_crush_mix = v;
    else if (id == "ADV_HPF_MANUAL") s.adv_hpf_manual_hz = v;
    else if (id == "ADV_LPF_MANUAL") s.adv_lpf_manual_hz = v;
    else if (id == "ADV_MID_FREQ") s.adv_mid_freq_hz = v;
    else if (id == "ADV_MID_GAIN") s.adv_mid_gain_db = v;
    else if (id == "ADV_PICK_BLEND") s.adv_pick_blend = v;
    else if (id == "ADV_PRE_SAT_DRIVE") s.adv_pre_sat_drive = v;
    else if (id == "ADV_STEREO_SPREAD") s.adv_stereo_spread = v;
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
        else if (a == "--sr") { o.sampleRate = next ("--sr").getDoubleValue(); o.haveSr = true; }
        else if (a == "--block-size") o.blockSize = next ("--block-size").getIntValue();
        else if (a == "--tail") o.tailSeconds = next ("--tail").getDoubleValue();
        else if (a == "--param")
        {
            auto kv = next ("--param");
            auto idx = kv.indexOfChar ('=');
            if (idx <= 0) { std::cerr << "bad --param\n"; return false; }
            o.params[kv.substring (0, idx).toStdString()] = kv.substring (idx + 1).getFloatValue();
        }
        else if (a == "--sweep")
        {
            auto spec = next ("--sweep");
            auto eq = spec.indexOfChar ('=');
            auto colon = spec.indexOfChar (':');
            if (eq <= 0 || colon <= eq) { std::cerr << "bad --sweep\n"; return false; }
            o.sweepId = spec.substring (0, eq).toStdString();
            o.sweepA = spec.substring (eq + 1, colon).getFloatValue();
            o.sweepB = spec.substring (colon + 1).getFloatValue();
            o.haveSweep = true;
        }
        else if (a == "--help" || a == "-h")
        {
            std::cout << "gk_cli --in in.wav --out out.wav [--json-metrics m.json]\n"
                         "       [--sr Hz] [--block-size N] [--tail sec]\n"
                         "       [--param ID=VAL ...] [--sweep ID=A:B]\n";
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

    const auto t0 = std::chrono::steady_clock::now();
    for (int pos = 0; pos < totalFrames; pos += blockSize)
    {
        const int n = juce::jmin (blockSize, totalFrames - pos);
        if (o.haveSweep && totalFrames > 0)
        {
            const float t = (float) pos / (float) juce::jmax (1, totalFrames - 1);
            const float v = o.sweepA + (o.sweepB - o.sweepA) * t;
            setSnapshotValue (snapshot, o.sweepId, v);
        }

        float* ptrs[2] = { buffer.getWritePointer (0, pos),
                           channels > 1 ? buffer.getWritePointer (1, pos) : nullptr };
        const float* cptrs[2] = { buffer.getReadPointer (0, pos),
                                  channels > 1 ? buffer.getReadPointer (1, pos) : nullptr };
        engine.processBlock (cptrs, ptrs, juce::jmin (channels, 2), n, snapshot);
    }
    const auto t1 = std::chrono::steady_clock::now();
    const double elapsed = std::chrono::duration<double> (t1 - t0).count();

    // Metrics over the original input region.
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

    // Write output.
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
    const float inRms  = rmsOf (original, 0, inFrames);
    const float outPeak = peakOf (buffer, 0, inFrames);
    const float outRms  = rmsOf (buffer, 0, inFrames);
    const double duration = (double) inFrames / sr;
    const double rtf = duration > 0.0 ? elapsed / duration : 0.0;

    juce::DynamicObject::Ptr m (new juce::DynamicObject());
    m->setProperty ("input", o.inPath);
    m->setProperty ("output", o.outPath);
    m->setProperty ("sample_rate", sr);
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
    m->setProperty ("elapsed_s", elapsed);
    m->setProperty ("rtf", rtf);
    m->setProperty ("tail_seconds", o.tailSeconds);
    m->setProperty ("sweep_applied", o.haveSweep);

    const auto json = juce::JSON::toString (juce::var (m.get()), true);
    if (o.jsonPath.isNotEmpty())
        juce::File::getCurrentWorkingDirectory().getChildFile (o.jsonPath)
            .replaceWithText (json);
    std::cout << json << std::endl;
    return 0;
}
