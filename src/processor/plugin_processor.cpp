#include "plugin_processor.h"
#include "plugin_editor.h"

namespace gk
{
GlitchKnightProcessor::GlitchKnightProcessor()
    : AudioProcessor (BusesProperties()
                          .withInput ("Input", juce::AudioChannelSet::stereo(), true)
                          .withOutput ("Output", juce::AudioChannelSet::stereo(), true)),
      apvts (*this, nullptr, "PARAMETERS", createParameterLayout())
{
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

    double bpm = 120.0;
    if (auto* ph = getPlayHead())
        if (auto pos = ph->getPosition())
            if (auto b = pos->getBpm())
                bpm = *b;

    engine.processBlock (buffer.getArrayOfReadPointers(),
                         buffer.getArrayOfWritePointers(),
                         numIn, numSamples, snapshot, bpm, &midi);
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
        auto apvtsState = state.getChildWithName (apvts.state.getType());
        if (apvtsState.isValid())
            apvts.replaceState (apvtsState);
    }
    else
    {
        // Backward compatibility: raw APVTS tree.
        apvts.replaceState (state);
    }
}
} // namespace gk

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()
{
    return new gk::GlitchKnightProcessor();
}
