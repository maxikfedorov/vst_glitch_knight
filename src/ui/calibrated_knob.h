#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "layout_data.h"
#include "sprite_mip_cache.h"

namespace gk
{
class MedievalLookAndFeel;
class MidiCcRouter;

/** One of the five white panel knobs.

    Draws a rotated sprite from the mip cache over a directional shadow, shows
    a compact hover/drag readout and supports fine drag, wheel and
    double-click reset. No static label is ever painted on the pedal face -
    the plate already carries every caption.
*/
class CalibratedKnob : public juce::Component,
                       public juce::SettableTooltipClient
{
public:
    CalibratedKnob (juce::AudioProcessorValueTreeState& state,
                    const ControlSpec& spec,
                    SpriteMipCache& cache,
                    MidiCcRouter* midiRouter = nullptr);

    ~CalibratedKnob() override = default;

    void paint (juce::Graphics&) override;
    bool hitTest (int x, int y) override;

    void mouseDown (const juce::MouseEvent&) override;
    void mouseDrag (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseDoubleClick (const juce::MouseEvent&) override;
    void mouseWheelMove (const juce::MouseEvent&, const juce::MouseWheelDetails&) override;
    void mouseEnter (const juce::MouseEvent&) override;
    void mouseExit (const juce::MouseEvent&) override;

    /** Scales the component contents for a given top-level scale factor. */
    void setDesignScale (float scale);

    float getNormalised() const noexcept { return norm; }

    /** Snapshot helper: force a readout for pixel audits. */
    void setForceReadoutForSnapshot (bool shouldShow) { forceReadout = shouldShow; repaint(); }

private:
    void setNorm (float newNorm, bool asGesturePart);
    juce::String readoutText() const;
    juce::String discordText() const;

    juce::AudioProcessorValueTreeState& apvts;
    juce::RangedAudioParameter* param = nullptr;
    juce::ParameterAttachment attachment;
    SpriteMipCache& mips;
    MidiCcRouter* router = nullptr;
    ControlSpec control;

    float norm = 0.0f;      // 0..1 view of the parameter
    float value = 0.0f;     // denormalised value (ms, %, dB...)
    float dragStart = 0.0f;
    bool dragging = false;
    bool fineDrag = false;
    bool hover = false;
    bool forceReadout = false;
    float designScale = 1.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (CalibratedKnob)
};
} // namespace gk
