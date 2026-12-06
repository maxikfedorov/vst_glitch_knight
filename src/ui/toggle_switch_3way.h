#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"

namespace gk
{
class MidiCcRouter;
/** CORE_INSTINCT three-position lever: CONSTANT (up) / TAIL (centre) / STRIKE (down).

    Click-only by design (no rotary drag). A click on the upper / middle /
    lower third selects that position; clicking the active zone or the nut
    cycles 0 -> 1 -> 2 -> 0. The invisible hitbox is extended to the right so
    the baked CONSTANT / TAIL / STRIKE captions are clickable too.
*/
class ToggleSwitch3Way : public juce::Component,
                         public juce::SettableTooltipClient
{
public:
    ToggleSwitch3Way (juce::AudioProcessorValueTreeState&, const ControlSpec&,
                      SpriteMipCache&, MidiCcRouter* midiRouter = nullptr);

    void paint (juce::Graphics&) override;
    bool hitTest (int x, int y) override;

    void mouseDown (const juce::MouseEvent&) override;

    void setDesignScale (float scale) { designScale = scale; repaint(); }
    void setExtraHitWidth (float px) { extraHitWidth = px; }

private:
    void setIndex (int newIndex, bool complete);
    juce::String spriteFor (int value) const;

    juce::AudioProcessorValueTreeState& apvts;
    juce::ParameterAttachment attachment;
    SpriteMipCache& mips;
    MidiCcRouter* router = nullptr;
    ControlSpec control;

    int index = 1;
    float designScale = 1.0f;
    float extraHitWidth = 0.0f;   // px in component space

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (ToggleSwitch3Way)
};
} // namespace gk
