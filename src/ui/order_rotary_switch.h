#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"

namespace gk
{
class MidiCcRouter;
/** Five-position ORDER rotary switch.

    APVTS indices keep their registry meaning (0 = I. SCREAM ... 4 = V. VEIL),
    while the physical pointer order follows the baked numerals left-to-right
    clockwise: IV, II, I, III, V. The arc is bounded: IV and V are mechanical
    barriers (no 360-degree wrap), and direct moves sweep along the real arc.
    A pointer always lands on the exact plate angle with a ~60 ms ease.
*/
class OrderRotarySwitch : public juce::Component,
                          public juce::SettableTooltipClient,
                          private juce::Timer
{
public:
    OrderRotarySwitch (juce::AudioProcessorValueTreeState&, const ControlSpec&,
                       SpriteMipCache&, MidiCcRouter* midiRouter = nullptr);

    void paint (juce::Graphics&) override;
    bool hitTest (int x, int y) override;

    void mouseDown (const juce::MouseEvent&) override;
    void mouseDrag (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseWheelMove (const juce::MouseEvent&, const juce::MouseWheelDetails&) override;

    void setDesignScale (float scale) { designScale = scale; repaint(); }
    int getIndex() const noexcept { return index; }
    int getPosition() const noexcept { return position; }
    void snapAnimationToTarget();
    void stepPositionBy (int delta);

    /** Physical order (plate, clockwise): APVTS indices 3,1,0,2,4. */
    static constexpr int plateOrder[5] = { 3, 1, 0, 2, 4 };

private:
    void timerCallback() override;
    void setPosition (int newPosition, bool completeGesture);
    void setApvtsIndex (int newIndex, bool completeGesture);
    void startAnimation (float target);
    void updateTooltip();
    static int positionOfIndex (int apvtsIndex);

    juce::AudioProcessorValueTreeState& apvts;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    SpriteMipCache& mips;
    MidiCcRouter* router = nullptr;
    ControlSpec control;

    int index = 0;          // APVTS choice index (0..4)
    int position = 2;       // plate position (0..4)
    int dragStartPos = 2;
    bool mouseDownInCentre = false;
    bool dragged = false;
    bool gestureOpen = false;
    float designScale = 1.0f;

    float currentAngle = -1.82f;
    float animStartAngle = -1.82f;
    float targetAngle = -1.82f;
    double animStartMs = 0.0;
    bool animating = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (OrderRotarySwitch)
};
} // namespace gk
