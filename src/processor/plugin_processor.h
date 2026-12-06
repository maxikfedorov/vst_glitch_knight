#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "glitch_knight_engine.h"
#include "parameter_layout.h"
#include "midi_cc_router.h"
#include <memory>

namespace gk
{
class GlitchKnightEditor;
class PresetManager;

class GlitchKnightProcessor : public juce::AudioProcessor,
                              private juce::ValueTree::Listener
{
public:
    GlitchKnightProcessor();
    ~GlitchKnightProcessor() override;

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

    juce::UndoManager& getUndoManager() noexcept { return undoManager; }
    gk::MidiCcRouter& getMidiCcRouter() noexcept { return midiCcRouter; }
    const gk::MidiCcRouter& getMidiCcRouter() const noexcept { return midiCcRouter; }

    bool isMixLocked() const noexcept { return mixLocked; }
    void setMixLocked (bool shouldLock) noexcept;

    PresetManager& getPresets() noexcept { return *presets; }

    bool isPresetDirty() const noexcept { return presetDirty.load(); }
    void markPresetDirty() noexcept { presetDirty.store (true); }
    void markPresetClean() noexcept { presetDirty.store (false); }

    /** A/B snapshot slots (outside the undo history by design). */
    void toggleAB();
    void copyAToB();
    void copyBToA();
    bool isShowingB() const noexcept { return showingB; }
    void setShowingBForSnapshot (bool b) noexcept { showingB = b; }

    /** UI settings (PropertiesFile, never APVTS). */
    juce::PropertiesFile* getSettings() noexcept { return settings.get(); }
    int getUiScalePercent() const;
    void setUiScalePercent (int percent);
    bool areTooltipsEnabled() const;
    void setTooltipsEnabled (bool shouldShow);

    /** IN/OUT meter telemetry (lock-free atomics). */
    float getMeterInDb() const noexcept  { return meterInDb.load (std::memory_order_relaxed); }
    float getMeterOutDb() const noexcept { return meterOutDb.load (std::memory_order_relaxed); }
    void setMeterOverrideForSnapshot (float inDb, float outDb);
    void clearMeterOverride() noexcept { meterOverride = false; }

    static constexpr const char* pluginVersion = "0.5.0";
    static constexpr const char* pluginCodename = "Glitch Knight";

private:
    void valueTreePropertyChanged (juce::ValueTree&, const juce::Identifier&) override;

    juce::UndoManager undoManager;
    gk::GlitchKnightEngine engine;
    gk::MidiCcRouter midiCcRouter;
    juce::AudioProcessorValueTreeState apvts;
    gk::ParameterSnapshot snapshot;
    std::unique_ptr<PresetManager> presets;
    std::unique_ptr<juce::PropertiesFile> settings;

    juce::ValueTree slotA, slotB;
    bool showingB = false;

    bool mixLocked = false;
    std::atomic<bool> presetDirty { false };

    std::atomic<float> meterInDb { -100.0f };
    std::atomic<float> meterOutDb { -100.0f };
    std::atomic<bool> meterOverride { false };
    float overrideInDb = -10.0f, overrideOutDb = -6.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (GlitchKnightProcessor)
};
} // namespace gk

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter();
