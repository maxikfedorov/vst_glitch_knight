#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"

namespace gk
{
/** CORE_INSTINCT three-position lever: CONSTANT (up) / TAIL (centre) / STRIKE (down). */
class ToggleSwitch3Way : public juce::Component,
                         public juce::SettableTooltipClient
{
public:
    ToggleSwitch3Way (juce::AudioProcessorValueTreeState&, const ControlSpec&, SpriteMipCache&);

    void paint (juce::Graphics&) override;
    bool hitTest (int x, int y) override;

    void mouseDown (const juce::MouseEvent&) override;
    void mouseDrag (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseWheelMove (const juce::MouseEvent&, const juce::MouseWheelDetails&) override;

    void setDesignScale (float scale) { designScale = scale; repaint(); }

private:
    void setIndex (int newIndex, bool complete);
    juce::String spriteFor (int value) const;

    juce::AudioProcessorValueTreeState& apvts;
    juce::ParameterAttachment attachment;
    SpriteMipCache& mips;
    ControlSpec control;

    int index = 1;
    int dragStartIndex = 1;
    bool dragging = false;
    float designScale = 1.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (ToggleSwitch3Way)
};
} // namespace gk
