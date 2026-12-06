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

    Rendering is a kinematic stack: a static nut base, a live drop shadow and
    a lever that is spring-animated on a 60 Hz timer.  All sprite transforms
    pivot around the physical hinge (128,128) of the 256 px design canvas.
*/
class ToggleSwitch3Way : public juce::Component,
                         public juce::SettableTooltipClient,
                         private juce::Timer
{
public:
    ToggleSwitch3Way (juce::AudioProcessorValueTreeState&, const ControlSpec&,
                      SpriteMipCache&, MidiCcRouter* midiRouter = nullptr);

    void paint (juce::Graphics&) override;
    bool hitTest (int x, int y) override;

    void mouseDown (const juce::MouseEvent&) override;

    void setDesignScale (float scale) { designScale = scale; repaint(); }
    void setExtraHitWidth (float px) { extraHitWidth = px; }

    // --- snapshot / test hooks -------------------------------------------
    /** Freezes the lever at an arbitrary animPos (-1.08..+1.08) and stops the
        spring timer.  Used by gk_ui_snapshot --toggle-strip. */
    void setAnimationProgressForSnapshot (float pos);
    /** Jumps straight to the current parameter target without a timer. */
    void snapAnimationToTarget();
    void setLeverHiddenForSnapshot (bool hidden) { hideLever = hidden; repaint(); }

    float getAnimationPosition() const noexcept { return animPos; }

private:
    void timerCallback() override;
    void updateSpring (float dt);
    void startSpring (float target);
    void ensureTimer();
    static float targetForIndex (int i) noexcept
    {
        return i == 0 ? -1.0f : (i == 2 ? 1.0f : 0.0f);
    }

    void setIndex (int newIndex, bool complete);

    juce::AudioProcessorValueTreeState& apvts;
    juce::ParameterAttachment attachment;
    SpriteMipCache& mips;
    MidiCcRouter* router = nullptr;
    ControlSpec control;

    int index = 1;
    float designScale = 1.0f;
    float extraHitWidth = 0.0f;   // px in component space

    float animPos = 0.0f;
    float animVel = 0.0f;
    float targetPos = 0.0f;
    float springOmega = 58.0f;
    float springZeta = 0.68f;
    bool ready = false;
    bool hideLever = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (ToggleSwitch3Way)
};
} // namespace gk
