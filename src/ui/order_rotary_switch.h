#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"

namespace gk
{
/** Five-position ORDER rotary switch.

    The white pointer always lands on the exact angle of the baked Roman
    numeral (I = -1.82 deg, II = -61.02, III = +61.61, IV = -120.29,
    V = +123.87 on a 12-o'clock-zero clockwise scale) with a ~60 ms eased
    settle animation.
*/
class OrderRotarySwitch : public juce::Component,
                          public juce::SettableTooltipClient,
                          private juce::Timer
{
public:
    OrderRotarySwitch (juce::AudioProcessorValueTreeState&, const ControlSpec&,
                       SpriteMipCache&);

    void paint (juce::Graphics&) override;
    bool hitTest (int x, int y) override;

    void mouseDown (const juce::MouseEvent&) override;
    void mouseDrag (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseWheelMove (const juce::MouseEvent&, const juce::MouseWheelDetails&) override;

    void setDesignScale (float scale) { designScale = scale; repaint(); }
    int getIndex() const noexcept { return index; }
    void snapAnimationToTarget();

private:
    void timerCallback() override;
    void setIndex (int newIndex, bool completeGesture);
    void startAnimation (float target);

    juce::AudioProcessorValueTreeState& apvts;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    SpriteMipCache& mips;
    ControlSpec control;

    int index = 0;
    int dragStartIndex = 0;
    bool dragging = false;
    float designScale = 1.0f;

    float currentAngle = -1.82f;
    float animStartAngle = -1.82f;
    float targetAngle = -1.82f;
    double animStartMs = 0.0;
    bool animating = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (OrderRotarySwitch)
};
} // namespace gk
