#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "advanced_layout.h"

namespace gk
{
class MidiCcRouter;

/** Compact vector knob used inside the Advanced drawer. */
class AdvMiniKnob : public juce::Component
{
public:
    AdvMiniKnob (juce::AudioProcessorValueTreeState&, MidiCcRouter&,
                 const AdvControlSpec&, int activeOrder);
    ~AdvMiniKnob() override = default;

    void paint (juce::Graphics&) override;
    void mouseDown (const juce::MouseEvent&) override;
    void mouseDrag (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseDoubleClick (const juce::MouseEvent&) override;
    void mouseWheelMove (const juce::MouseEvent&, const juce::MouseWheelDetails&) override;

    void setDesignScale (float s) { scale = s; repaint(); }
    void setActiveOrder (int order) { activeOrder = order; repaint(); }
    void refreshFromState() { repaint(); }

    const juce::String& getParamId() const noexcept { return spec.id; }

    /** Test hook for --presets-audit: same path as a real mouse drag. */
    bool runAutoUnlinkTest();

private:
    void setNorm (float newNorm, bool partOfGesture);
    void unlinkPurgeIfNeeded();
    bool isDimmed() const;
    bool isRelevant() const;
    juce::String valueText() const;
    juce::String linkedText() const;

    juce::AudioProcessorValueTreeState& apvts;
    MidiCcRouter& router;
    AdvControlSpec spec;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    float value = 0.0f, norm = 0.0f;
    float dragStartNorm = 0.0f;
    float scale = 1.0f;
    int activeOrder = 0;
    int paramIndex = -1;
    bool dragging = false, fine = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AdvMiniKnob)
};

class AdvTogglePill : public juce::Component
{
public:
    AdvTogglePill (juce::AudioProcessorValueTreeState&, MidiCcRouter&,
                   const AdvControlSpec&);
    ~AdvTogglePill() override = default;

    void paint (juce::Graphics&) override;
    void mouseDown (const juce::MouseEvent&) override;
    void setDesignScale (float s) { scale = s; repaint(); }
    void refreshFromState() { repaint(); }

private:
    void setBool (bool on);
    juce::AudioProcessorValueTreeState& apvts;
    MidiCcRouter& router;
    AdvControlSpec spec;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    bool value = false;
    float scale = 1.0f;
    int paramIndex = -1;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AdvTogglePill)
};

class AdvDropdown : public juce::Component
{
public:
    AdvDropdown (juce::AudioProcessorValueTreeState&, MidiCcRouter&,
                 const AdvControlSpec&);
    ~AdvDropdown() override = default;

    void paint (juce::Graphics&) override;
    void mouseDown (const juce::MouseEvent&) override;
    void setDesignScale (float s) { scale = s; repaint(); }
    void refreshFromState() { repaint(); }

private:
    void showMenu();
    void setIndex (int index);
    juce::AudioProcessorValueTreeState& apvts;
    MidiCcRouter& router;
    AdvControlSpec spec;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    int value = 0;
    float scale = 1.0f;
    int paramIndex = -1;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AdvDropdown)
};

class AdvNoteStepper : public juce::Component
{
public:
    AdvNoteStepper (juce::AudioProcessorValueTreeState&, MidiCcRouter&,
                    const AdvControlSpec&);
    ~AdvNoteStepper() override = default;

    void paint (juce::Graphics&) override;
    void mouseDown (const juce::MouseEvent&) override;
    void mouseDrag (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseWheelMove (const juce::MouseEvent&, const juce::MouseWheelDetails&) override;
    void setDesignScale (float s) { scale = s; repaint(); }
    void refreshFromState() { repaint(); }

private:
    void step (int delta);
    void setValue (int next, bool complete);
    juce::AudioProcessorValueTreeState& apvts;
    MidiCcRouter& router;
    AdvControlSpec spec;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    int value = 60;
    int dragStartValue = 60;
    float dragStartY = 0.0f;
    bool dragging = false;
    bool didDrag = false;
    float scale = 1.0f;
    int paramIndex = -1;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AdvNoteStepper)
};

class AdvSegmented : public juce::Component
{
public:
    AdvSegmented (juce::AudioProcessorValueTreeState&, MidiCcRouter&,
                  const AdvControlSpec&);
    ~AdvSegmented() override = default;

    void paint (juce::Graphics&) override;
    void mouseDown (const juce::MouseEvent&) override;
    void setDesignScale (float s) { scale = s; repaint(); }
    void refreshFromState() { repaint(); }

private:
    void setIndex (int index);
    juce::AudioProcessorValueTreeState& apvts;
    MidiCcRouter& router;
    AdvControlSpec spec;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    int value = 0;
    float scale = 1.0f;
    int paramIndex = -1;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AdvSegmented)
};
} // namespace gk
