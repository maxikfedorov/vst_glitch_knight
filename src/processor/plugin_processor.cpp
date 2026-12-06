#include "plugin_processor.h"
#include "plugin_editor.h"
#include "preset_manager.h"

namespace gk
{
namespace
{
juce::PropertiesFile::Options settingsOptions()
{
    juce::PropertiesFile::Options opts;
    opts.applicationName = "GlitchKnight";
    opts.filenameSuffix = ".settings";
    opts.folderName = "GlitchKnight";
    opts.osxLibrarySubFolder = "Application Support";
    return opts;
}
} // namespace

GlitchKnightProcessor::GlitchKnightProcessor()
    : AudioProcessor (BusesProperties()
                          .withInput ("Input", juce::AudioChannelSet::stereo(), true)
                          .withOutput ("Output", juce::AudioChannelSet::stereo(), true)),
      apvts (*this, &undoManager, "PARAMETERS", createParameterLayout())
{
    settings = std::make_unique<juce::PropertiesFile> (settingsOptions());
    mixLocked = (bool) settings->getBoolValue ("mixLock", mixLocked);
    midiCcRouter.initialise (apvts, settings.get());

    presets = std::make_unique<PresetManager> (*this);

    slotA = apvts.copyState();
    slotB = slotA.createCopy();

    apvts.state.addListener (this);
}

GlitchKnightProcessor::~GlitchKnightProcessor()
{
    apvts.state.removeListener (this);
}

void GlitchKnightProcessor::valueTreePropertyChanged (juce::ValueTree&, const juce::Identifier&)
{
    presetDirty.store (true);
}

void GlitchKnightProcessor::prepareToPlay (double sampleRate, int samplesPerBlock)
{
    engine.prepare (sampleRate, samplesPerBlock);
    fillSnapshot (apvts, snapshot);
}

bool GlitchKnightProcessor::isBusesLayoutSupported (const BusesLayout& layouts) const
{
    const auto in = layouts.getMainInputChannelSet();
    const auto out = layouts.getMainOutputChannelSet();

    if (in != out)
        return false;

    return in == juce::AudioChannelSet::mono()
        || in == juce::AudioChannelSet::stereo();
}

void GlitchKnightProcessor::processBlock (juce::AudioBuffer<float>& buffer,
                                          juce::MidiBuffer& midi)
{
    juce::ScopedNoDenormals noDenormals;

    const int numIn = getTotalNumInputChannels();
    const int numOut = getTotalNumOutputChannels();
    const int numSamples = buffer.getNumSamples();

    for (int ch = numIn; ch < numOut; ++ch)
        buffer.clear (ch, 0, numSamples);

    if (numIn <= 0 || numSamples <= 0)
        return;

    fillSnapshot (apvts, snapshot);
    midiCcRouter.process (midi, snapshot.sys_midi_channel);
    // A learned/mapped CC may have just changed a parameter; refresh the POD.
    fillSnapshot (apvts, snapshot);

    double bpm = 120.0;
    if (auto* ph = getPlayHead())
        if (auto pos = ph->getPosition())
            if (auto b = pos->getBpm())
                bpm = *b;

    engine.processBlock (buffer.getArrayOfReadPointers(),
                         buffer.getArrayOfWritePointers(),
                         numIn, numSamples, snapshot, bpm, &midi);

    if (meterOverride.load (std::memory_order_relaxed))
    {
        meterInDb.store (overrideInDb, std::memory_order_relaxed);
        meterOutDb.store (overrideOutDb, std::memory_order_relaxed);
    }
    else
    {
        meterInDb.store (engine.getInPeakDb(), std::memory_order_relaxed);
        meterOutDb.store (engine.getPeakDb(), std::memory_order_relaxed);
    }
}

juce::AudioProcessorEditor* GlitchKnightProcessor::createEditor()
{
    return new GlitchKnightEditor (*this);
}

void GlitchKnightProcessor::getStateInformation (juce::MemoryBlock& destData)
{
    juce::ValueTree state ("GlitchKnightState");
    state.appendChild (apvts.copyState(), nullptr);
    // Non-automatable UI state lives outside the APVTS tree, so presets never wipe it.
    state.setProperty ("mixLock", mixLocked, nullptr);
    state.setProperty ("showingB", showingB, nullptr);
    state.setProperty ("presetIndex", presets->getCurrentIndex(), nullptr);
    state.appendChild (midiCcRouter.createState(), nullptr);

    if (auto xml = state.createXml())
        copyXmlToBinary (*xml, destData);
}

void GlitchKnightProcessor::setStateInformation (const void* data, int sizeInBytes)
{
    auto xml = getXmlFromBinary (data, sizeInBytes);
    if (xml == nullptr)
        return;

    auto state = juce::ValueTree::fromXml (*xml);
    if (! state.isValid())
        return;

    if (state.hasType ("GlitchKnightState"))
    {
        mixLocked = (bool) state.getProperty ("mixLock", false);
        showingB = (bool) state.getProperty ("showingB", false);
        auto apvtsState = state.getChildWithName (apvts.state.getType());
        if (apvtsState.isValid())
            apvts.replaceState (apvtsState);

        if (auto map = state.getChildWithName ("midiCcMap"); map.isValid())
            midiCcRouter.restoreState (map);

        const int idx = (int) state.getProperty ("presetIndex", 0);
        presets->loadPreset (idx);
    }
    else
    {
        // Backward compatibility: raw APVTS tree.
        apvts.replaceState (state);
    }
}

void GlitchKnightProcessor::setMixLocked (bool shouldLock) noexcept
{
    mixLocked = shouldLock;
    if (settings != nullptr)
        settings->setValue ("mixLock", mixLocked);
}

void GlitchKnightProcessor::toggleAB()
{
    auto loadSlot = [this] (const juce::ValueTree& source)
    {
        if (! source.isValid())
            return;
        const float lockedMix = apvts.getRawParameterValue ("SYS_MIX")->load();
        undoManager.beginNewTransaction ("A/B compare");
        apvts.replaceState (source);
        if (mixLocked)
            if (auto* p = apvts.getParameter ("SYS_MIX"))
                p->setValueNotifyingHost (p->convertTo0to1 (lockedMix));
        markPresetClean();
    };

    if (! showingB)
    {
        slotA = apvts.copyState();
        showingB = true;
        loadSlot (slotB);
    }
    else
    {
        slotB = apvts.copyState();
        showingB = false;
        loadSlot (slotA);
    }
}

void GlitchKnightProcessor::copyAToB()
{
    if (! showingB)
        slotA = apvts.copyState();
    if (slotA.isValid())
        slotB = slotA.createCopy();
}

void GlitchKnightProcessor::copyBToA()
{
    if (showingB)
        slotB = apvts.copyState();
    if (slotB.isValid())
        slotA = slotB.createCopy();
}

int GlitchKnightProcessor::getUiScalePercent() const
{
    if (settings == nullptr)
        return 100;
    const int v = settings->getIntValue ("uiScale", 100);
    static const int allowed[] = { 85, 100, 115, 130, 150 };
    for (const int a : allowed)
        if (v == a)
            return v;
    return 100;
}

void GlitchKnightProcessor::setUiScalePercent (int percent)
{
    if (settings != nullptr)
        settings->setValue ("uiScale", percent);
}

bool GlitchKnightProcessor::areTooltipsEnabled() const
{
    return settings == nullptr ? true : settings->getBoolValue ("tooltips", true);
}

void GlitchKnightProcessor::setTooltipsEnabled (bool shouldShow)
{
    if (settings != nullptr)
        settings->setValue ("tooltips", shouldShow);
}

void GlitchKnightProcessor::setMeterOverrideForSnapshot (float inDb, float outDb)
{
    overrideInDb = inDb;
    overrideOutDb = outDb;
    meterOverride.store (true, std::memory_order_relaxed);
}
} // namespace gk

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()
{
    return new gk::GlitchKnightProcessor();
}
