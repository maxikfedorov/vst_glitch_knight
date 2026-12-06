#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include <juce_gui_basics/juce_gui_basics.h>
#include <memory>

#include "layout_data.h"
#include "sprite_mip_cache.h"
#include "medieval_look_and_feel.h"
#include "top_system_bar.h"
#include "about_overlay.h"
#include "advanced_layout.h"
#include "spotlight_overlay.h"
#include "advanced_drawer.h"

namespace gk
{
class GlitchKnightProcessor;
class CalibratedKnob;
class OrderRotarySwitch;
class ToggleSwitch3Way;
class FootswitchButton;
class GlowLed;
class PresetDropdownPreview;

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
    void setOrderForSnapshot (int apvtsIndex);
    void setKnobNormForSnapshot (const juce::String& paramId, float norm);
    void setInstinctForSnapshot (int index);
    void setInstinctAnimationForSnapshot (float pos);
    void setInstinctLeverHiddenForSnapshot (bool hidden);
    bool saveInstinctProbe (const juce::File& file, float scaleFactor);
    void setEngagePressedForSnapshot (bool pressed);
    void setLogoHoverForSnapshot (bool hovered);
    void setPresetListOpenForSnapshot (bool open);
    void setAdvancedOpenForSnapshot (bool open);
    void setAdvancedTabForSnapshot (int tab);
    void setAdvancedLinkForSnapshot (bool linked);
    void setAdvancedTelemetryForSnapshot (float strike, float tail, float env);
    bool saveAdvScrollProbe (const juce::File& file, float scaleFactor);
    bool runPurgeAutoUnlinkTest();
    bool runCcLearnTest();
    bool runPresetsAudit (const juce::File& jsonFile);
    bool runOrderSnapTest (juce::String& summary);
    bool saveControlProbe (const juce::File& file, const juce::String& controlId,
                           float scaleFactor);
    void setPresetDirtyForSnapshot (bool dirty);
    void setPresetTextOverrideForSnapshot (const juce::String& text);
    void setCopyFlashForSnapshot (float progress, bool toB);
    void setMixReadoutForSnapshot (bool on);
    void stepOrderForSnapshot (int delta);

private:
    void timerCallback() override;
    void updateIndicators();
    void showAbout (bool shouldShow);
    void updateTooltipWindow();
    void rebuildBackgroundCache();
    float designScale() const;
    float physicalScale() const;

    GlitchKnightProcessor& processor;
    const LayoutData& layout;
    SpriteMipCache mips;
    MedievalLookAndFeel lnf;
    std::unique_ptr<juce::TooltipWindow> tooltip;

    juce::Image backdrop, bodyImage;
    juce::Image backdropCache, bodyCache;
    int cacheW = 0, cacheH = 0;
    float cachePsf = 0.0f;

    juce::OwnedArray<CalibratedKnob> knobs;
    std::unique_ptr<OrderRotarySwitch> orderSwitch;
    std::unique_ptr<ToggleSwitch3Way> instinct;
    std::unique_ptr<FootswitchButton> engage, siege;
    juce::OwnedArray<GlowLed> leds;

    TopSystemBar bar;
    AdvancedLayout advLayout;
    std::unique_ptr<SpotlightOverlay> spotlight;
    std::unique_ptr<AdvancedDrawer> advanced;
    AboutOverlay about;
    std::unique_ptr<PresetDropdownPreview> presetPreview;

    int ticks = 0;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (GlitchKnightEditor)
};
} // namespace gk
