#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include <juce_gui_basics/juce_gui_basics.h>
#include <memory>

#include "layout_data.h"
#include "sprite_mip_cache.h"
#include "medieval_look_and_feel.h"
#include "top_system_bar.h"
#include "about_overlay.h"

namespace gk
{
class GlitchKnightProcessor;
class CalibratedKnob;
class OrderRotarySwitch;
class ToggleSwitch3Way;
class FootswitchButton;
class GlowLed;

/** Fixed-size 960 x 720 pedal editor, implemented with the 4A-rev2 contract. */
class GlitchKnightEditor : public juce::AudioProcessorEditor,
                           private juce::Timer
{
public:
    explicit GlitchKnightEditor (GlitchKnightProcessor&);
    ~GlitchKnightEditor() override;

    void paint (juce::Graphics&) override;
    void resized() override;
    bool keyPressed (const juce::KeyPress&) override;

    /** Discrete UI scaling only: direct setSize, never setTransform. */
    void setUiScale (float scale);
    void setUiScalePercent (int percent);

    static constexpr int baseWidth  = 960;
    static constexpr int baseHeight = 720;

    // --- snapshot / pixel-audit helpers -------------------------------------
    void setMetersForSnapshot (float inDb, float outDb);
    void snapAnimationsForSnapshot();
    void setAboutVisibleForSnapshot (bool visible);
    void setAbShowingBForSnapshot (bool showingB);
    void setSiegePressedForSnapshot (bool pressed);
    void setForceReadoutsForSnapshot (bool shouldShow);
    void setPresetForSnapshot (int index);
    void updateIndicatorsForSnapshot();

private:
    void timerCallback() override;
    void updateIndicators();
    void showAbout (bool shouldShow);
    void updateTooltipWindow();
    float designScale() const;

    GlitchKnightProcessor& processor;
    const LayoutData& layout;
    SpriteMipCache mips;
    MedievalLookAndFeel lnf;
    std::unique_ptr<juce::TooltipWindow> tooltip;

    juce::Image backdrop, bodyImage;

    juce::OwnedArray<CalibratedKnob> knobs;
    std::unique_ptr<OrderRotarySwitch> orderSwitch;
    std::unique_ptr<ToggleSwitch3Way> instinct;
    std::unique_ptr<FootswitchButton> engage, siege;
    juce::OwnedArray<GlowLed> leds;

    TopSystemBar bar;
    AboutOverlay about;

    int ticks = 0;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (GlitchKnightEditor)
};
} // namespace gk
