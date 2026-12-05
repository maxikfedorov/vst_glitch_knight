#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "glitch_knight_engine.h"
#include "parameter_layout.h"

namespace gk
{
class GlitchKnightEditor;

class GlitchKnightProcessor : public juce::AudioProcessor
{
public:
    GlitchKnightProcessor();
    ~GlitchKnightProcessor() override = default;

    void prepareToPlay (double sampleRate, int samplesPerBlock) override;
    void releaseResources() override {}
    bool isBusesLayoutSupported (const BusesLayout& layouts) const override;
    void processBlock (juce::AudioBuffer<float>&, juce::MidiBuffer&) override;

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }

    const juce::String getName() const override { return "Glitch Knight"; }
    bool acceptsMidi() const override { return true; }
    bool producesMidi() const override { return false; }
    bool isMidiEffect() const override { return false; }
    double getTailLengthSeconds() const override { return 0.0; }

    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram (int) override {}
    const juce::String getProgramName (int) override { return {}; }
    void changeProgramName (int, const juce::String&) override {}

    void getStateInformation (juce::MemoryBlock&) override;
    void setStateInformation (const void* data, int sizeInBytes) override;

    juce::AudioProcessorValueTreeState& getApvts() noexcept { return apvts; }
    const juce::AudioProcessorValueTreeState& getApvts() const noexcept { return apvts; }

    gk::GlitchKnightEngine& getEngine() noexcept { return engine; }

    bool isMixLocked() const noexcept { return mixLocked; }
    void setMixLocked (bool shouldLock) noexcept { mixLocked = shouldLock; }

    static constexpr const char* pluginVersion = "0.1.0-skeleton";

private:
    gk::GlitchKnightEngine engine;
    juce::AudioProcessorValueTreeState apvts;
    gk::ParameterSnapshot snapshot;
    bool mixLocked = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (GlitchKnightProcessor)
};
} // namespace gk

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter();
