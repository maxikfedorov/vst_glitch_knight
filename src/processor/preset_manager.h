#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include <functional>
#include <vector>

namespace gk
{
class GlitchKnightProcessor;

/** Factory + user presets, dirty tracking and mix-lock aware state swaps. */
class PresetManager
{
public:
    explicit PresetManager (GlitchKnightProcessor&);

    juce::StringArray getPresetNames() const;
    int getCurrentIndex() const noexcept { return currentIndex; }
    juce::String getCurrentName() const;
    juce::String getCurrentDisplayName() const;

    /** Machine-readable factory dump for validate_iter_5b.py. */
    juce::var exportFactoryPresets() const;

    void loadPreset (int index);
    void loadNext();
    void loadPrevious();

    /** Contextual save: overwrite the current user preset, or save-as when
        the current preset is read-only (factory) / shift-clicked. */
    bool savePreset (bool forceSaveAs);
    bool savePresetAs (const juce::String& name);

    void resetToInit();

    juce::File getPresetDirectory() const;

    /** Fired on the message thread after a preset has been applied, so the
        UI can snap (rather than animate) its mechanical controls. */
    std::function<void()> onPresetLoaded;

private:
    struct FactoryPreset
    {
        juce::String name;
        std::vector<std::pair<juce::String, float>> values;
    };

    void buildFactoryPresets();
    void rebuildList();
    void applyFactory (const FactoryPreset&);
    void applyApvtsState (const juce::ValueTree&);
    void setParam (const juce::String& id, float rawValue);

    GlitchKnightProcessor& processor;
    std::vector<FactoryPreset> factory;
    juce::StringArray names;
    juce::Array<juce::File> userFiles;   // parallel to the user part of names
    int factoryCount = 0;
    int currentIndex = 0;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (PresetManager)
};
} // namespace gk
