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
