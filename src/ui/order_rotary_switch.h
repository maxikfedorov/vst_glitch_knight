#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"

namespace gk
{
class MidiCcRouter;
/** Five-position ORDER rotary switch (mechanical detent, no animation).

    APVTS indices keep their registry meaning (0 = I. SCREAM ... 4 = V. VEIL),
    while the physical pointer order follows the baked numerals left-to-right
    clockwise: IV, II, I, III, V. The arc is bounded: IV and V are mechanical
    barriers (no 360-degree wrap). Every position change snaps the pointer to
    the exact plate angle in the same frame (0 ms); drags accumulate 26 logical
    px per detent, the wheel moves exactly one detent and a sector click jumps
    straight to the nearest baked numeral.
*/
class OrderRotarySwitch : public juce::Component,
                          public juce::SettableTooltipClient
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
    float getCurrentAngle() const noexcept { return currentAngle; }
    bool isAnimating() const noexcept { return false; }
    void snapAnimationToTarget();
    void stepPositionBy (int delta);

    /** Physical order (plate, clockwise): APVTS indices 3,1,0,2,4. */
    static constexpr int plateOrder[5] = { 3, 1, 0, 2, 4 };

private:
    void setPosition (int newPosition, bool completeGesture);
    void setApvtsIndex (int newIndex, bool completeGesture);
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
    float dragAccum = 0.0f;
    float lastDragX = 0.0f, lastDragY = 0.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (OrderRotarySwitch)
};
} // namespace gk
