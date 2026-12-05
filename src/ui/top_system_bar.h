#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"
#include "medieval_look_and_feel.h"

namespace gk
{
class GlitchKnightProcessor;

/** 960 x 48 top system bar: brand/About, Undo/Redo, A|B, presets, Save,
    ADVANCED, MIX+Lock, OUT, IN/OUT meters and the settings menu. */
class TopSystemBar : public juce::Component
{
public:
    TopSystemBar (GlitchKnightProcessor&, const LayoutData&, SpriteMipCache&,
                  MedievalLookAndFeel&);
    ~TopSystemBar() override;

    void paint (juce::Graphics&) override;
    void paintOverChildren (juce::Graphics&) override;
    void resized() override;
    void mouseDown (const juce::MouseEvent&) override;

    void setDesignScale (float scale);
    void refreshState();
    void setLevels (float inDb, float outDb);
    void snapMetersForSnapshot (float inDb, float outDb);

    std::function<void()> onAboutRequested;
    std::function<void (int)> onScaleRequested;
    std::function<void (bool)> onTooltipsToggled;

    void setAboutOpen (bool isOpen) { aboutOpen = isOpen; repaint(); }

private:
    class BarButton;

    juce::Rectangle<float> scaled (const juce::String& id) const;
    void drawBrand (juce::Graphics&);
    void drawMeters (juce::Graphics&);
    void drawStar (juce::Graphics&);
    void showSettingsMenu();
    void updateAttachments();

    GlitchKnightProcessor& processor;
    const LayoutData& layout;
    SpriteMipCache& mips;
    MedievalLookAndFeel& lnf;

    juce::OwnedArray<BarButton> buttons;
    juce::ComboBox presetBox;
    juce::Slider mixKnob, outKnob;
    std::unique_ptr<juce::AudioProcessorValueTreeState::SliderAttachment> mixAtt, outAtt;

    BarButton* undoBtn = nullptr;
    BarButton* redoBtn = nullptr;
    BarButton* abBtn = nullptr;
    BarButton* lockBtn = nullptr;

    float designScale = 1.0f;
    bool aboutOpen = false;

    float meterIn = -100.0f, meterOut = -100.0f;
    float holdIn = -100.0f, holdOut = -100.0f;
    double holdInMs = 0.0, holdOutMs = 0.0;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (TopSystemBar)
};
} // namespace gk
