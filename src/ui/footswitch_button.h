#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"

namespace gk
{
class MidiCcRouter;
/** Physical footswitch with the approved 4A-rev2 press animation.

    4C geometry: visual base/button ratio ~0.662 (reference 0.6304 * 1.05),
    press 55 ms / release 90 ms @ 60 FPS, scale 1.00 -> 0.955,
    dy 0 -> +1.1 px, brightness 1.00 -> 0.84. A dark-steel backing ring sits
    under the cap so no black gap can appear at the top-left of the well.
*/
class FootswitchButton : public juce::Component,
                         public juce::SettableTooltipClient,
                         private juce::Timer
{
public:
    FootswitchButton (juce::AudioProcessorValueTreeState&,
                      const ControlSpec&,
                      SpriteMipCache&,
                      bool alwaysLatch,
                      const juce::String& latchParamId = {},
                      MidiCcRouter* midiRouter = nullptr);

    ~FootswitchButton() override = default;

    void paint (juce::Graphics&) override;
    bool hitTest (int x, int y) override;

    void mouseDown (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseExit (const juce::MouseEvent&) override;

    void setDesignScale (float scale) { designScale = scale; repaint(); }
    bool isLatchMode() const;
    void snapAnimationToTarget();
    void setPressedForSnapshot (bool pressed);

private:
    void timerCallback() override;
    void updateTarget();
    void setParam (bool on, bool complete);

    juce::AudioProcessorValueTreeState& apvts;
    juce::RangedAudioParameter* param = nullptr;
    juce::RangedAudioParameter* latchParam = nullptr;
    juce::ParameterAttachment attachment;
    SpriteMipCache& mips;
    MidiCcRouter* router = nullptr;
    ControlSpec control;
    bool alwaysLatch = false;

    bool paramOn = false;
    bool mouseHeld = false;
    bool snapshotPressed = false;
    bool useSnapshotState = false;
    bool gestureOpen = false;
    float press = 0.0f;          // 0 released .. 1 pressed
    float targetPress = 0.0f;
    double lastMs = 0.0;
    float designScale = 1.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (FootswitchButton)
};
} // namespace gk
