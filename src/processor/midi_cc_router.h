#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include <atomic>
#include <array>

namespace gk
{
/** Lock-free MIDI CC -> APVTS parameter map.

    The audio thread only touches atomics and the already allocated APVTS
    parameters. Settings persistence is deferred to the message thread via
    AsyncUpdater so processBlock never allocates or blocks.
*/
class MidiCcRouter : private juce::AsyncUpdater
{
public:
    MidiCcRouter();

    void initialise (juce::AudioProcessorValueTreeState& state,
                     juce::PropertiesFile* settingsFile);

    /** Called from processBlock. No allocation, no locks. */
    void process (const juce::MidiBuffer& midi, int midiChannel);

    /** MIDI-learn: right-click a control, then move any CC. */
    void armLearnForId (const juce::String& paramId);
    void armLearn (int paramIndex);
    void cancelLearn() noexcept;

    bool isLearning (int paramIndex) const noexcept;
    int  getLearnParamIndex() const noexcept { return learnTarget.load (std::memory_order_relaxed); }
    int  getLastLearnedCc() const noexcept { return lastLearnedCc.load (std::memory_order_relaxed); }
    juce::uint32 getRevision() const noexcept { return revision.load (std::memory_order_acquire); }

    int  getParamIndexForId (const juce::String& paramId) const noexcept;
    juce::String getParamIdForIndex (int index) const;
    int  getCcForParam (int paramIndex) const noexcept;
    int  getParamForCc (int cc) const noexcept;
    int  getMappedCount() const noexcept;

    void clearAll();
    void clearParam (int paramIndex);

    /** Restore/save helpers (message thread). */
    juce::ValueTree createState() const;
    void restoreState (const juce::ValueTree& tree);
    void loadFromSettings();
    void saveToSettings();

    static constexpr int numParameters = 53;

private:
    void handleAsyncUpdate() override;
    void applyMappedCc (int paramIndex, int ccValue) noexcept;

    juce::AudioProcessorValueTreeState* apvts = nullptr;
    juce::PropertiesFile* settings = nullptr;
    juce::StringArray paramIds;

    std::array<std::atomic<int>, 128> ccToParam;
    std::atomic<int> learnTarget { -1 };
    std::atomic<int> lastLearnedCc { -1 };
    std::atomic<juce::uint32> revision { 0 };
    std::atomic<bool> pendingSettingsSave { false };

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (MidiCcRouter)
};
} // namespace gk
