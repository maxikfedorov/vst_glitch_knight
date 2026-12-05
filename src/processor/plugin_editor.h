#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include <juce_gui_basics/juce_gui_basics.h>

namespace gk
{
class GlitchKnightProcessor;

/** Minimal fixed-size editor skeleton: embedded pedal body + system bar stub. */
class GlitchKnightEditor : public juce::AudioProcessorEditor
{
public:
    explicit GlitchKnightEditor (GlitchKnightProcessor&);
    ~GlitchKnightEditor() override = default;

    void paint (juce::Graphics&) override;
    void resized() override {}

    /** Discrete UI scaling only: direct setSize, never setTransform. */
    void setUiScale (float scale);

    static constexpr int baseWidth  = 640;
    static constexpr int baseHeight = 683;

private:
    GlitchKnightProcessor& processor;
    juce::Image bodyImage;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (GlitchKnightEditor)
};
} // namespace gk
