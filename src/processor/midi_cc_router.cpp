#include "midi_cc_router.h"

namespace gk
{
namespace
{
constexpr const char* kMapProperty = "midiCcMap";
}

MidiCcRouter::MidiCcRouter()
{
    for (auto& slot : ccToParam)
        slot.store (-1, std::memory_order_relaxed);
}

void MidiCcRouter::initialise (juce::AudioProcessorValueTreeState& state,
                               juce::PropertiesFile* settingsFile)
{
    apvts = &state;
    settings = settingsFile;
    paramIds.clearQuick();

    const auto& params = state.processor.getParameters();
    for (auto* p : params)
        if (auto* withId = dynamic_cast<juce::AudioProcessorParameterWithID*> (p))
            paramIds.add (withId->paramID);

    loadFromSettings();
}

void MidiCcRouter::process (const juce::MidiBuffer& midi, int midiChannel)
{
    if (apvts == nullptr)
        return;

    for (const auto meta : midi)
    {
        const auto msg = meta.getMessage();
        if (! msg.isController())
            continue;

        const int ch = msg.getChannel();
        if (midiChannel != 0 && ch != midiChannel)
            continue;

        const int cc = msg.getControllerNumber();
        const int value = msg.getControllerValue();
        if (cc < 0 || cc > 127)
            continue;

        const int target = learnTarget.load (std::memory_order_relaxed);
        if (target >= 0)
        {
            ccToParam[(size_t) cc].store (target, std::memory_order_relaxed);
            lastLearnedCc.store (cc, std::memory_order_relaxed);
            learnTarget.store (-1, std::memory_order_relaxed);
            revision.fetch_add (1, std::memory_order_release);
            pendingSettingsSave.store (true, std::memory_order_relaxed);
            triggerAsyncUpdate();
            applyMappedCc (target, value);
            continue;
        }

        const int paramIndex = ccToParam[(size_t) cc].load (std::memory_order_relaxed);
        if (paramIndex >= 0)
            applyMappedCc (paramIndex, value);
    }
}

void MidiCcRouter::applyMappedCc (int paramIndex, int ccValue) noexcept
{
    if (apvts == nullptr || paramIndex < 0 || paramIndex >= paramIds.size())
        return;

    if (auto* p = apvts->getParameter (paramIds[paramIndex]))
        p->setValueNotifyingHost (juce::jlimit (0.0f, 1.0f, (float) ccValue / 127.0f));
}

void MidiCcRouter::armLearnForId (const juce::String& paramId)
{
    armLearn (getParamIndexForId (paramId));
}

void MidiCcRouter::armLearn (int paramIndex)
{
    learnTarget.store (juce::isPositiveAndBelow (paramIndex, paramIds.size())
                           ? paramIndex : -1,
                       std::memory_order_relaxed);
    revision.fetch_add (1, std::memory_order_release);
}

void MidiCcRouter::cancelLearn() noexcept
{
    learnTarget.store (-1, std::memory_order_relaxed);
    revision.fetch_add (1, std::memory_order_release);
}

bool MidiCcRouter::isLearning (int paramIndex) const noexcept
{
    return learnTarget.load (std::memory_order_relaxed) == paramIndex
        && paramIndex >= 0;
}

int MidiCcRouter::getParamIndexForId (const juce::String& paramId) const noexcept
{
    return paramIds.indexOf (paramId);
}

juce::String MidiCcRouter::getParamIdForIndex (int index) const
{
    return juce::isPositiveAndBelow (index, paramIds.size()) ? paramIds[index] : juce::String();
}

int MidiCcRouter::getCcForParam (int paramIndex) const noexcept
{
    for (int cc = 0; cc < 128; ++cc)
        if (ccToParam[(size_t) cc].load (std::memory_order_relaxed) == paramIndex)
            return cc;
    return -1;
}

int MidiCcRouter::getParamForCc (int cc) const noexcept
{
    if (cc < 0 || cc > 127)
        return -1;
    return ccToParam[(size_t) cc].load (std::memory_order_relaxed);
}

int MidiCcRouter::getMappedCount() const noexcept
{
    int n = 0;
    for (const auto& slot : ccToParam)
        if (slot.load (std::memory_order_relaxed) >= 0)
            ++n;
    return n;
}

void MidiCcRouter::clearAll()
{
    for (auto& slot : ccToParam)
        slot.store (-1, std::memory_order_relaxed);
    lastLearnedCc.store (-1, std::memory_order_relaxed);
    revision.fetch_add (1, std::memory_order_release);
    saveToSettings();
}

void MidiCcRouter::clearParam (int paramIndex)
{
    for (auto& slot : ccToParam)
        if (slot.load (std::memory_order_relaxed) == paramIndex)
            slot.store (-1, std::memory_order_relaxed);
    revision.fetch_add (1, std::memory_order_release);
    saveToSettings();
}

juce::ValueTree MidiCcRouter::createState() const
{
    juce::ValueTree tree (kMapProperty);
    for (int cc = 0; cc < 128; ++cc)
    {
        const int param = ccToParam[(size_t) cc].load (std::memory_order_relaxed);
        if (param < 0)
            continue;
        juce::ValueTree entry ("cc");
        entry.setProperty ("number", cc, nullptr);
        entry.setProperty ("param", param, nullptr);
        tree.appendChild (entry, nullptr);
    }
    return tree;
}

void MidiCcRouter::restoreState (const juce::ValueTree& tree)
{
    for (auto& slot : ccToParam)
        slot.store (-1, std::memory_order_relaxed);

    if (tree.isValid() && tree.hasType (kMapProperty))
    {
        for (int i = 0; i < tree.getNumChildren(); ++i)
        {
            const auto child = tree.getChild (i);
            const int cc = (int) child.getProperty ("number", -1);
            const int param = (int) child.getProperty ("param", -1);
            if (juce::isPositiveAndBelow (cc, 128)
                && juce::isPositiveAndBelow (param, paramIds.size()))
                ccToParam[(size_t) cc].store (param, std::memory_order_relaxed);
        }
    }
    revision.fetch_add (1, std::memory_order_release);
}

void MidiCcRouter::loadFromSettings()
{
    if (settings == nullptr)
        return;

    for (auto& slot : ccToParam)
        slot.store (-1, std::memory_order_relaxed);

    const auto encoded = settings->getValue (kMapProperty);
    for (const auto& token : juce::StringArray::fromTokens (encoded, ";", ""))
    {
        const int colon = token.indexOfChar (':');
        if (colon <= 0)
            continue;
        const int cc = token.substring (0, colon).getIntValue();
        const int param = token.substring (colon + 1).getIntValue();
        if (juce::isPositiveAndBelow (cc, 128)
            && juce::isPositiveAndBelow (param, paramIds.size()))
            ccToParam[(size_t) cc].store (param, std::memory_order_relaxed);
    }
    revision.fetch_add (1, std::memory_order_release);
}

void MidiCcRouter::saveToSettings()
{
    if (settings == nullptr)
        return;

    juce::StringArray tokens;
    for (int cc = 0; cc < 128; ++cc)
    {
        const int param = ccToParam[(size_t) cc].load (std::memory_order_relaxed);
        if (param >= 0)
            tokens.add (juce::String (cc) + ":" + juce::String (param));
    }
    settings->setValue (kMapProperty, tokens.joinIntoString (";"));
    settings->saveIfNeeded();
}

void MidiCcRouter::handleAsyncUpdate()
{
    if (pendingSettingsSave.exchange (false, std::memory_order_relaxed))
        saveToSettings();
}
} // namespace gk
