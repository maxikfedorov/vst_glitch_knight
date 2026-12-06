#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"
#include "medieval_look_and_feel.h"

namespace gk
{
class GlitchKnightProcessor;
class MidiCcRouter;

/** 28 px gold-arc mini knob used for MIX / OUT with hover readout,
    double-click reset and Shift fine drag. */
class MiniKnob : public juce::Component,
                 public juce::SettableTooltipClient
{
public:
    MiniKnob (juce::AudioProcessorValueTreeState&, const juce::String& paramId,
              const juce::String& label, int decimals, const juce::String& suffix,
              bool showSign, MidiCcRouter* midiRouter = nullptr);

    void paint (juce::Graphics&) override;
    void mouseDown (const juce::MouseEvent&) override;
    void mouseDrag (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseDoubleClick (const juce::MouseEvent&) override;
    void mouseEnter (const juce::MouseEvent&) override;
    void mouseExit (const juce::MouseEvent&) override;

    void setDesignScale (float s) { designScale = s; repaint(); }
    bool isActive() const noexcept { return hover || dragging || forceReadout; }
    void setForceReadoutForSnapshot (bool on) { forceReadout = on; repaint(); }
    juce::String displayText() const;

private:
    void setNorm (float newNorm, bool partOfGesture);

    juce::AudioProcessorValueTreeState& apvts;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    MidiCcRouter* router = nullptr;
    juce::String paramId, label, suffix;
    int decimals = 0;
    bool showSign = false;
    float norm = 0.0f;
    float value = 0.0f;
    float dragStartNorm = 0.0f;
    bool dragging = false;
    bool fine = false;
    bool hover = false;
    bool forceReadout = false;
    float designScale = 1.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (MiniKnob)
};

/** 960 x 48 top system bar: brand/About, Undo/Redo, A > B cluster, presets,
    Save, ADVANCED, MIX+Lock, OUT, IN/OUT meters and the settings menu. */
class TopSystemBar : public juce::Component,
                     private juce::Timer
{
public:
    TopSystemBar (GlitchKnightProcessor&, const LayoutData&, SpriteMipCache&,
                  MedievalLookAndFeel&);
    ~TopSystemBar() override;

    void paint (juce::Graphics&) override;
    void paintOverChildren (juce::Graphics&) override;
    void resized() override;
    void mouseDown (const juce::MouseEvent&) override;
    void mouseMove (const juce::MouseEvent&) override;
    void mouseExit (const juce::MouseEvent&) override;

    void setDesignScale (float scale);
    void refreshState();
    void setLevels (float inDb, float outDb);
    void snapMetersForSnapshot (float inDb, float outDb);

    std::function<void()> onAboutRequested;
    std::function<void()> onAdvancedRequested;
    std::function<void (int)> onScaleRequested;
    std::function<void (bool)> onTooltipsToggled;

    void setAboutOpen (bool isOpen) { aboutOpen = isOpen; repaint(); }
    void setAdvancedOpen (bool isOpen);
    void setLogoHoverForSnapshot (bool on) { logoHover = on; repaint(); }
    void setPresetTextOverrideForSnapshot (const juce::String& text);
    void setCopyFlashForSnapshot (float progress, bool toB);
    void setMixReadoutForSnapshot (bool on)
    {
        if (mixKnob) mixKnob->setForceReadoutForSnapshot (on);
        repaint();
    }

private:
    class BarButton;

    juce::Rectangle<float> scaled (const juce::String& id) const;
    void drawBrand (juce::Graphics&);
    void drawMeters (juce::Graphics&);
    void drawStar (juce::Graphics&);
    void drawMiniReadouts (juce::Graphics&);
    void drawPresetText (juce::Graphics&);
    void drawCopyFlash (juce::Graphics&);
    void startCopyFlash (bool toB);
    void timerCallback() override;
    juce::String elidePreset (const juce::String& text, float maxWidth) const;
    void showSettingsMenu();

    GlitchKnightProcessor& processor;
    const LayoutData& layout;
    SpriteMipCache& mips;
    MedievalLookAndFeel& lnf;

    juce::OwnedArray<BarButton> buttons;
    juce::ComboBox presetBox;
    std::unique_ptr<MiniKnob> mixKnob, outKnob;

    BarButton* undoBtn = nullptr;
    BarButton* redoBtn = nullptr;
    BarButton* abA = nullptr;
    BarButton* abB = nullptr;
    BarButton* copyAB = nullptr;
    BarButton* lockBtn = nullptr;
    BarButton* advancedBtn = nullptr;

    float designScale = 1.0f;
    bool aboutOpen = false;
    bool advancedOpen = false;
    bool logoHover = false;

    float meterIn = -100.0f, meterOut = -100.0f;
    float holdIn = -100.0f, holdOut = -100.0f;
    double holdInMs = 0.0, holdOutMs = 0.0;
    double lastMeterMs = 0.0;
    double clipInUntil = 0.0, clipOutUntil = 0.0;

    juce::String presetOverride;
    double copyFlashStart = 0.0;
    bool copyFlashToB = false;
    bool copyFlashSnapshot = false;
    float copyFlashSnapshotProgress = 0.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (TopSystemBar)
};
} // namespace gk
