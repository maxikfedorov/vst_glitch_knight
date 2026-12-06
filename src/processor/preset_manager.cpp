#include "preset_manager.h"
#include "plugin_processor.h"

namespace gk
{
namespace
{
constexpr const char* kPresetWildcard = "*.gkpreset";

}

PresetManager::PresetManager (GlitchKnightProcessor& p) : processor (p)
{
    buildFactoryPresets();
    rebuildList();
    processor.markPresetClean();
}

namespace
{
std::vector<std::pair<juce::String, float>> advDefaults()
{
    return {
        { "ADV_INPUT_TRIM", 0.0f }, { "ADV_GATE_ENABLE", 0.0f },
        { "ADV_GATE_THRESHOLD", -60.0f }, { "ADV_GATE_RELEASE", 80.0f },
        { "ADV_BRAIN_SENS", 50.0f }, { "ADV_BRAIN_ATTACK", 5.0f },
        { "ADV_BRAIN_RELEASE", 100.0f }, { "ADV_BRAIN_BPF_LO", 150.0f },
        { "ADV_BRAIN_BPF_HI", 4000.0f }, { "ADV_BRAIN_MIDI", 0.0f },
        { "ADV_SIEGE_LATCH", 0.0f }, { "ADV_BPM_SYNC", 0.0f },
        { "ADV_CLEAVE_DIV", 3.0f }, { "ADV_XFADE_MS", 3.0f },
        { "ADV_ZC_SNAP", 0.0f }, { "ADV_DRIFT_SHAPE", 0.0f },
        { "ADV_THRU_DUCK", 50.0f }, { "ADV_TEMPORAL_FB", 0.0f },
        { "ADV_DRIFT_CENTS", 0.0f }, { "ADV_PITCH_MIX", 100.0f },
        { "ADV_PITCH_SMOOTH", 1.0f }, { "ADV_PITCH_MICRO", 0.0f },
        { "ADV_COMB_DELAY", 8.0f }, { "ADV_COMB_FEEDBACK", 40.0f },
        { "ADV_RING_FS_MORPH", 50.0f }, { "ADV_BIT_DEPTH", 16.0f },
        { "ADV_SR_REDUCE", 1.0f }, { "ADV_CRUSH_MIX", 0.0f },
        { "ADV_MIDI_PITCH_FOLLOW", 0.0f }, { "ADV_HPF_MANUAL", 30.0f },
        { "ADV_LPF_MANUAL", 20000.0f }, { "ADV_MID_FREQ", 2200.0f },
        { "ADV_MID_GAIN", 0.0f }, { "ADV_PICK_BLEND", 50.0f },
        { "ADV_PRE_SAT_DRIVE", 0.0f }, { "ADV_PURGE_LINK", 1.0f },
        { "ADV_SIGNAL_ORDER", 0.0f }, { "ADV_STEREO_SPREAD", 0.0f },
        { "ADV_MIDI_NOTE_MIN", 24.0f }, { "ADV_MIDI_NOTE_MAX", 96.0f },
        { "ADV_PITCHBEND_RANGE", 12.0f }
    };
}
} // namespace

void PresetManager::buildFactoryPresets()
{
    factory.clear();

    FactoryPreset init;
    init.name = juce::String::fromUTF8 ("00  \xc2\xb7  Init");
    factory.push_back (std::move (init));

    FactoryPreset p1;
    p1.name = juce::String::fromUTF8 ("01  \xc2\xb7  I. SCREAM \xe2\x80\x94 +24 Lead");
    p1.values = {
        { "CORE_ORDER", 0 }, { "CORE_INSTINCT", 0 }, { "CORE_WRATH", 0.55f },
        { "CORE_DISCORD", 0.17f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.35f },
        { "CORE_PURGE", 0.70f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
    };
    factory.push_back (std::move (p1));

    FactoryPreset p2;
    p2.name = juce::String::fromUTF8 ("02  \xc2\xb7  II. CYBER \xe2\x80\x94 Mirar Chug");
    p2.values = {
        { "CORE_ORDER", 1 }, { "CORE_INSTINCT", 0 }, { "CORE_WRATH", 0.55f },
        { "CORE_DISCORD", 0.55f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.40f },
        { "CORE_PURGE", 0.80f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
    };
    factory.push_back (std::move (p2));

    FactoryPreset p3;
    p3.name = juce::String::fromUTF8 ("03  \xc2\xb7  III. SHARD \xe2\x80\x94 Raptio Breakdown");
    p3.values = {
        { "CORE_ORDER", 2 }, { "CORE_INSTINCT", 2 }, { "CORE_WRATH", 0.70f },
        { "CORE_DISCORD", 0.50f }, { "CORE_CLEAVE", 40.0f }, { "CORE_DECAY", 0.65f },
        { "CORE_PURGE", 0.60f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
    };
    factory.push_back (std::move (p3));

    FactoryPreset p4;
    p4.name = juce::String::fromUTF8 ("04  \xc2\xb7  I. SCREAM \xe2\x80\x94 IMD Choking Drone");
    p4.values = {
        { "CORE_ORDER", 0 }, { "CORE_INSTINCT", 1 }, { "CORE_WRATH", 0.75f },
        { "CORE_DISCORD", 0.0f }, { "CORE_CLEAVE", 10.0f }, { "CORE_DECAY", 0.60f },
        { "CORE_PURGE", 0.75f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
    };
    factory.push_back (std::move (p4));

    FactoryPreset p5;
    p5.name = juce::String::fromUTF8 ("05  \xc2\xb7  IV. FORGE \xe2\x80\x94 Tuned Scrapes");
    p5.values = {
        { "CORE_ORDER", 3 }, { "CORE_INSTINCT", 2 }, { "CORE_WRATH", 0.65f },
        { "CORE_DISCORD", 0.50f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.50f },
        { "CORE_PURGE", 0.45f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
    };
    factory.push_back (std::move (p5));

    FactoryPreset p6;
    p6.name = juce::String::fromUTF8 ("06  \xc2\xb7  V. VEIL \xe2\x80\x94 Corrupted Clean");
    p6.values = {
        { "CORE_ORDER", 4 }, { "CORE_INSTINCT", 1 }, { "CORE_WRATH", 0.30f },
        { "CORE_DISCORD", 0.50f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.25f },
        { "CORE_PURGE", 0.10f }, { "SYS_MIX", 40.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
    };
    factory.push_back (std::move (p6));

    auto addFull = [this] (const juce::String& name, std::vector<std::pair<juce::String, float>> overrides)
    {
        FactoryPreset p;
        p.name = name;
        p.values = advDefaults();
        p.values.insert (p.values.end(), overrides.begin(), overrides.end());
        factory.push_back (std::move (p));
    };

    addFull (juce::String::fromUTF8 ("07  \xc2\xb7  HLB Thall Octave Scream"), {
        { "CORE_ORDER", 0 }, { "CORE_INSTINCT", 0 }, { "CORE_WRATH", 0.62f },
        { "CORE_DISCORD", 0.17f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.40f },
        { "CORE_PURGE", 0.78f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", -1.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
        { "ADV_PITCH_MICRO", 7.0f }, { "ADV_COMB_DELAY", 6.5f },
        { "ADV_COMB_FEEDBACK", 52.0f }, { "ADV_PRE_SAT_DRIVE", 25.0f },
        { "ADV_PURGE_LINK", 0.0f }, { "ADV_HPF_MANUAL", 95.0f },
        { "ADV_LPF_MANUAL", 9000.0f }, { "ADV_MID_GAIN", 1.5f }
    });
    addFull (juce::String::fromUTF8 ("08  \xc2\xb7  Dynamic Tail Bloom"), {
        { "CORE_ORDER", 0 }, { "CORE_INSTINCT", 1 }, { "CORE_WRATH", 0.62f },
        { "CORE_DISCORD", 0.33f }, { "CORE_CLEAVE", 80.0f }, { "CORE_DECAY", 0.55f },
        { "CORE_PURGE", 0.50f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
        { "ADV_THRU_DUCK", 68.0f }, { "ADV_TEMPORAL_FB", 24.0f },
        { "ADV_XFADE_MS", 4.0f }, { "ADV_PITCH_MICRO", 3.0f }
    });
    addFull (juce::String::fromUTF8 ("09  \xc2\xb7  Cyber-Pick Industrial"), {
        { "CORE_ORDER", 1 }, { "CORE_INSTINCT", 2 }, { "CORE_WRATH", 0.60f },
        { "CORE_DISCORD", 0.55f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.42f },
        { "CORE_PURGE", 0.82f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", -6.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
        { "ADV_RING_FS_MORPH", 72.0f }, { "ADV_SR_REDUCE", 8.0f },
        { "ADV_BIT_DEPTH", 10.0f }, { "ADV_CRUSH_MIX", 38.0f },
        { "ADV_PRE_SAT_DRIVE", 45.0f }, { "ADV_PURGE_LINK", 0.0f },
        { "ADV_HPF_MANUAL", 110.0f }, { "ADV_LPF_MANUAL", 8000.0f }
    });
    addFull (juce::String::fromUTF8 ("10  \xc2\xb7  Karplus Metallic Percussion"), {
        { "CORE_ORDER", 3 }, { "CORE_INSTINCT", 2 }, { "CORE_WRATH", 0.65f },
        { "CORE_DISCORD", 0.50f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.50f },
        { "CORE_PURGE", 0.45f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
        { "ADV_PICK_BLEND", 85.0f }, { "ADV_COMB_FEEDBACK", 92.0f },
        { "ADV_COMB_DELAY", 8.0f }, { "ADV_MIDI_PITCH_FOLLOW", 1.0f },
        { "ADV_SR_REDUCE", 2.0f }, { "ADV_PURGE_LINK", 0.0f },
        { "ADV_HPF_MANUAL", 70.0f }, { "ADV_LPF_MANUAL", 12000.0f }
    });
    addFull (juce::String::fromUTF8 ("11  \xc2\xb7  Reverse Tape-Stop Ambience"), {
        { "CORE_ORDER", 2 }, { "CORE_INSTINCT", 1 }, { "CORE_WRATH", 0.55f },
        { "CORE_DISCORD", 0.50f }, { "CORE_CLEAVE", 120.0f }, { "CORE_DECAY", 0.70f },
        { "CORE_PURGE", 0.35f }, { "SYS_MIX", 55.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
        { "ADV_SIEGE_LATCH", 1.0f }, { "ADV_DRIFT_SHAPE", 3.0f },
        { "ADV_TEMPORAL_FB", 18.0f }, { "ADV_XFADE_MS", 5.5f }
    });
    addFull (juce::String::fromUTF8 ("12  \xc2\xb7  Lo-Fi Shoegaze Veil"), {
        { "CORE_ORDER", 4 }, { "CORE_INSTINCT", 1 }, { "CORE_WRATH", 0.30f },
        { "CORE_DISCORD", 0.50f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.25f },
        { "CORE_PURGE", 0.12f }, { "SYS_MIX", 38.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
        { "ADV_BIT_DEPTH", 12.0f }, { "ADV_LPF_MANUAL", 7500.0f },
        { "ADV_TEMPORAL_FB", 18.0f }, { "ADV_PURGE_LINK", 0.0f },
        { "ADV_DRIFT_CENTS", -8.0f }
    });
    addFull (juce::String::fromUTF8 ("13  \xc2\xb7  Stereo Synth Mutator"), {
        { "CORE_ORDER", 1 }, { "CORE_INSTINCT", 0 }, { "CORE_WRATH", 0.50f },
        { "CORE_DISCORD", 0.55f }, { "CORE_CLEAVE", 60.0f }, { "CORE_DECAY", 0.45f },
        { "CORE_PURGE", 0.60f }, { "SYS_MIX", 100.0f }, { "SYS_OUTPUT", 0.0f },
        { "CORE_ENGAGE", 1.0f }, { "CORE_SIEGE", 0.0f },
        { "ADV_STEREO_SPREAD", 72.0f }, { "ADV_SIGNAL_ORDER", 1.0f },
        { "ADV_PITCH_SMOOTH", 1.0f }, { "ADV_RING_FS_MORPH", 60.0f }
    });
}

juce::var PresetManager::exportFactoryPresets() const
{
    juce::Array<juce::var> out;
    for (const auto& preset : factory)
    {
        juce::DynamicObject::Ptr obj (new juce::DynamicObject());
        obj->setProperty ("name", preset.name);
        juce::DynamicObject::Ptr values (new juce::DynamicObject());
        for (const auto& [id, value] : preset.values)
            values->setProperty (juce::Identifier (id), value);
        obj->setProperty ("values", juce::var (values.get()));
        out.add (juce::var (obj.get()));
    }
    return juce::var (out);
}

juce::File PresetManager::getPresetDirectory() const
{
    return juce::File::getSpecialLocation (juce::File::userDocumentsDirectory)
        .getChildFile ("Fedorov")
        .getChildFile ("GlitchKnight")
        .getChildFile ("Presets");
}

void PresetManager::rebuildList()
{
    names.clear();
    userFiles.clearQuick();

    for (const auto& f : factory)
        names.add (f.name);

    factoryCount = names.size();

    const auto dir = getPresetDirectory();
    if (dir.isDirectory())
    {
        juce::Array<juce::File> found;
        dir.findChildFiles (found, juce::File::findFiles, false, kPresetWildcard);
        found.sort();
        for (const auto& f : found)
        {
            names.add (f.getFileNameWithoutExtension());
            userFiles.add (f);
        }
    }
}

juce::String PresetManager::getCurrentName() const
{
    if (juce::isPositiveAndBelow (currentIndex, names.size()))
        return names[currentIndex];
    return "Init";
}

juce::String PresetManager::getCurrentDisplayName() const
{
    const auto n = getCurrentName();
    // Compact display: "I. SCREAM - +24 Lead" style without the numeric prefix.
    const auto sep = n.indexOf (juce::String::fromUTF8 ("\xc2\xb7"));
    if (sep > 0)
    {
        auto tail = n.substring (sep + 2).trim();
        return tail;
    }
    return n;
}

juce::StringArray PresetManager::getPresetNames() const
{
    return names;
}

void PresetManager::setParam (const juce::String& id, float rawValue)
{
    auto& apvts = processor.getApvts();
    if (auto* p = apvts.getParameter (id))
        p->setValueNotifyingHost (p->convertTo0to1 (rawValue));
}

void PresetManager::applyFactory (const FactoryPreset& preset)
{
    processor.getUndoManager().beginNewTransaction ("Preset: " + preset.name);

    const float lockedMix = processor.getApvts()
                                .getRawParameterValue ("SYS_MIX")->load();

    if (preset.values.empty())
    {
        // Init: every parameter returns to its declared default.
        for (auto* p : processor.getParameters())
            p->setValueNotifyingHost (p->getDefaultValue());
    }
    else
    {
        for (const auto& [id, value] : preset.values)
            setParam (id, value);
    }

    if (processor.isMixLocked())
        setParam ("SYS_MIX", lockedMix);

    processor.markPresetClean();
}

void PresetManager::applyApvtsState (const juce::ValueTree& state)
{
    if (! state.isValid())
        return;

    const float lockedMix = processor.getApvts()
                                .getRawParameterValue ("SYS_MIX")->load();

    processor.getUndoManager().beginNewTransaction ("Preset state");
    processor.getApvts().replaceState (state);

    if (processor.isMixLocked())
        setParam ("SYS_MIX", lockedMix);

    processor.markPresetClean();
}

void PresetManager::loadPreset (int index)
{
    if (! juce::isPositiveAndBelow (index, names.size()))
        return;

    currentIndex = index;

    if (index < factoryCount)
    {
        applyFactory (factory[(size_t) index]);
        if (onPresetLoaded != nullptr)
            onPresetLoaded();
        return;
    }

    const int userIndex = index - factoryCount;
    if (! juce::isPositiveAndBelow (userIndex, userFiles.size()))
        return;

    auto xml = juce::XmlDocument::parse (userFiles[userIndex]);
    if (xml == nullptr)
        return;

    auto tree = juce::ValueTree::fromXml (*xml);
    if (! tree.isValid())
        return;

    if (tree.hasType ("GlitchKnightPreset"))
    {
        auto child = tree.getChildWithName (processor.getApvts().state.getType());
        if (child.isValid())
            applyApvtsState (child);
    }
    else
    {
        applyApvtsState (tree);
    }

    if (onPresetLoaded != nullptr)
        onPresetLoaded();
}

void PresetManager::loadNext()
{
    if (names.isEmpty())
        return;
    loadPreset ((currentIndex + 1) % names.size());
}

void PresetManager::loadPrevious()
{
    if (names.isEmpty())
        return;
    loadPreset ((currentIndex - 1 + names.size()) % names.size());
}

bool PresetManager::savePreset (bool forceSaveAs)
{
    const bool isUserPreset = currentIndex >= factoryCount;
    if (isUserPreset && ! forceSaveAs)
    {
        const auto file = userFiles[currentIndex - factoryCount];
        juce::ValueTree root ("GlitchKnightPreset");
        root.setProperty ("name", file.getFileNameWithoutExtension(), nullptr);
        root.appendChild (processor.getApvts().copyState(), nullptr);

        if (auto xml = root.createXml())
        {
            if (file.replaceWithText (xml->toString()))
            {
                processor.markPresetClean();
                return true;
            }
        }
        return false;
    }

    // Save As / factory overwrite: derive a unique name.
    auto base = getCurrentDisplayName();
    if (base.isEmpty())
        base = "User Preset";
    base = base.replaceCharacters ("/:*?\"<>|", "---------");

    const auto dir = getPresetDirectory();
    dir.createDirectory();
    juce::File file = dir.getChildFile (base + ".gkpreset");
    int suffix = 2;
    while (file.existsAsFile())
        file = dir.getChildFile (base + " " + juce::String (suffix++) + ".gkpreset");

    juce::ValueTree root ("GlitchKnightPreset");
    root.setProperty ("name", file.getFileNameWithoutExtension(), nullptr);
    root.appendChild (processor.getApvts().copyState(), nullptr);

    if (auto xml = root.createXml())
    {
        if (file.replaceWithText (xml->toString()))
        {
            rebuildList();
            currentIndex = names.size() - 1;
            processor.markPresetClean();
            return true;
        }
    }
    return false;
}

bool PresetManager::savePresetAs (const juce::String& name)
{
    const auto dir = getPresetDirectory();
    dir.createDirectory();
    auto clean = name.replaceCharacters ("/:*?\"<>|", "---------").trim();
    if (clean.isEmpty())
        clean = "User Preset";
    auto file = dir.getChildFile (clean + ".gkpreset");

    juce::ValueTree root ("GlitchKnightPreset");
    root.setProperty ("name", clean, nullptr);
    root.appendChild (processor.getApvts().copyState(), nullptr);

    if (auto xml = root.createXml())
    {
        if (file.replaceWithText (xml->toString()))
        {
            rebuildList();
            currentIndex = names.size() - 1;
            processor.markPresetClean();
            return true;
        }
    }
    return false;
}

void PresetManager::resetToInit()
{
    loadPreset (0);
}
} // namespace gk
