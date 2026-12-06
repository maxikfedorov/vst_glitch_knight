#include "calibrated_knob.h"
#include "midi_cc_router.h"
#include "ui_theme.h"
#include "ui_drawing.h"
#include <cmath>

namespace gk
{
namespace
{
constexpr float kStartAngle = -135.0f;
constexpr float kEndAngle   =  135.0f;

int nearestAnchor (float norm)
{
    return juce::jlimit (0, 6, juce::roundToInt (norm * 6.0f));
}

juce::String formatDb (float db)
{
    return (db > 0.0f ? "+" : "") + juce::String (db, 1) + " dB";
}
} // namespace

CalibratedKnob::CalibratedKnob (juce::AudioProcessorValueTreeState& state,
                                const ControlSpec& spec,
                                SpriteMipCache& cache,
                                MidiCcRouter* midiRouter)
    : apvts (state),
      mips (cache),
      router (midiRouter),
      control (spec),
      attachment (*state.getParameter (spec.id),
                  [this] (float v)
                  {
                      // ParameterAttachment delivers the DENORMALISED value.
                      value = v;
                      norm = param != nullptr ? param->convertTo0to1 (v) : v;
                      repaint();
                  },
                  state.undoManager)
{
    param = apvts.getParameter (control.id);
    setTooltip (control.label);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
}

void CalibratedKnob::setDesignScale (float scale)
{
    if (std::abs (scale - designScale) > 1.0e-4f)
    {
        designScale = scale;
        repaint();
    }
}

bool CalibratedKnob::hitTest (int x, int y)
{
    const auto c = getLocalBounds().toFloat().getCentre();
    const float r = (float) getWidth() * 0.25f * 1.12f;
    return c.getDistanceFrom ({ (float) x, (float) y }) <= r;
}

void CalibratedKnob::paint (juce::Graphics& g)
{
    const float side = (float) juce::jmin (getWidth(), getHeight());
    const float d = side * 0.5f;
    const auto centre = getLocalBounds().toFloat().getCentre();
    const float s = designScale;

    draw::softShadow (g, centre, d * 0.5f, { 2.0f * s, 5.0f * s }, d * 0.13f, 0.53f);

    const float spriteSize = d / juce::jmax (0.1f, control.spriteFraction);
    const float psf = juce::jmax (1.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
    auto sprite = mips.get (control.sprite, spriteSize, psf, 2.0f);
    if (sprite.isValid())
    {
        const float angle = juce::degreesToRadians (kStartAngle + norm * (kEndAngle - kStartAngle));
        const float w = (float) sprite.getWidth();
        const float h = (float) sprite.getHeight();
        const float k = spriteSize / w;
        const auto transform = juce::AffineTransform::translation (-w * 0.5f, -h * 0.5f)
                                   .scaled (k, k)
                                   .translated (centre.x, centre.y)
                                   .rotated (angle, centre.x, centre.y);
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImageTransformed (sprite, transform, false);
    }
    else
    {
        g.setColour (juce::Colour (0xffb9b2a4));
        g.fillEllipse (juce::Rectangle<float> (d, d).withCentre (centre));
    }

    if (hover || dragging || forceReadout)
    {
        g.setColour (theme::gold().withAlpha (0.35f));
        g.drawEllipse (juce::Rectangle<float> (d * 1.08f, d * 1.08f).withCentre (centre), 1.0f);
    }

    const bool showReadout = hover || dragging || forceReadout;
    if (showReadout)
    {
        const auto text = readoutText();
        const float fs = juce::jmax (10.0f, d * 0.21f);
        const juce::Font f = theme::boldFont (fs);
        const float w = juce::jmax (d * 1.05f, f.getStringWidthFloat (text) + fs * 0.9f);
        const float h = fs * 1.55f;
        juce::Rectangle<float> box (w, h);
        box.setCentre ({ centre.x, centre.y - d * 0.72f });
        box = box.constrainedWithin (getLocalBounds().toFloat());

        g.setColour (juce::Colour (0xf0181510));
        g.fillRoundedRectangle (box, 3.0f);
        g.setColour (theme::barOutline());
        g.drawRoundedRectangle (box, 3.0f, 1.0f);
        g.setColour (theme::activeText());
        g.setFont (f);
        g.drawText (text, box, juce::Justification::centred, false);
    }
}

juce::String CalibratedKnob::readoutText() const
{
    if (param == nullptr)
        return control.label;

    if (control.id == "CORE_DISCORD")
        return discordText();

    if (control.id == "CORE_CLEAVE")
        return juce::String (value, value >= 100.0f ? 0 : 1) + " ms";

    if (control.id == "SYS_OUTPUT")
        return formatDb (value);

    if (control.id == "SYS_MIX")
        return juce::String (juce::roundToInt (value)) + " %";

    return juce::String (juce::roundToInt (value * 100.0f)) + " %";
}

juce::String CalibratedKnob::discordText() const
{
    int order = 0;
    if (auto* p = apvts.getParameter ("CORE_ORDER"))
        order = juce::jlimit (0, 4, juce::roundToInt (p->convertFrom0to1 (p->getValue())));

    const int idx = nearestAnchor (norm);
    static const int intervals[7]   = { -12, -1, 0, 1, 6, 11, 12 };
    static const int ringHz[7]      = { 20, 110, 300, 700, 1200, 2500, 5000 };
    static const int fsHz[7]        = { -1000, -500, -100, 0, 250, 600, 1000 };
    static const double combMs[7]   = { 1.5, 3.0, 5.0, 8.0, 12.0, 18.0, 25.0 };
    static const int cents[7]       = { -50, -25, -8, 0, 8, 25, 50 };

    switch (order)
    {
        case 0:
            return juce::String (intervals[idx] > 0 ? "+" : "") + juce::String (intervals[idx]) + " st";
        case 1:
            return "Ring " + juce::String (ringHz[idx]) + " Hz  /  "
                 + juce::String (fsHz[idx] > 0 ? "+" : "") + juce::String (fsHz[idx]) + " Hz";
        case 2:
            return juce::String (combMs[idx], 1) + " ms";
        case 3:
        {
            const int note = 28 + juce::roundToInt (norm * 36.0f);
            const double freq = 440.0 * std::pow (2.0, (note - 69) / 12.0);
            return juce::MidiMessage::getMidiNoteName (note, true, true, 3)
                 + "  " + juce::String (juce::roundToInt (freq)) + " Hz";
        }
        default:
            return juce::String (cents[idx] > 0 ? "+" : "") + juce::String (cents[idx]) + " c";
    }
}

void CalibratedKnob::setNorm (float newNorm, bool asGesturePart)
{
    const float clamped = juce::jlimit (0.0f, 1.0f, newNorm);
    if (param == nullptr)
        return;
    const float denorm = param->convertFrom0to1 (clamped);
    if (asGesturePart)
        attachment.setValueAsPartOfGesture (denorm);
    else
        attachment.setValueAsCompleteGesture (denorm);
    repaint();
}

void CalibratedKnob::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu() && router != nullptr)
    {
        const int index = router->getParamIndexForId (control.id);
        if (e.mods.isShiftDown())
            router->clearParam (index);
        else
            router->armLearn (index);
        repaint();
        return;
    }
    dragStart = norm;
    dragging = true;
    fineDrag = e.mods.isShiftDown();
    attachment.beginGesture();
    repaint();
}

void CalibratedKnob::mouseDrag (const juce::MouseEvent& e)
{
    const float range = 170.0f * juce::jmax (0.5f, designScale);
    const float dy = (float) (e.getMouseDownY() - e.y);
    const float sensitivity = fineDrag ? 0.22f : 1.0f;
    setNorm (dragStart + (dy / range) * sensitivity, true);
}

void CalibratedKnob::mouseUp (const juce::MouseEvent&)
{
    if (dragging)
    {
        dragging = false;
        attachment.endGesture();
        apvts.copyState();   // flush into the just-finished transaction
        repaint();
    }
}

void CalibratedKnob::mouseDoubleClick (const juce::MouseEvent&)
{
    if (param != nullptr)
    {
        attachment.setValueAsCompleteGesture (param->getDefaultValue());
        apvts.copyState();
    }
}

void CalibratedKnob::mouseWheelMove (const juce::MouseEvent&,
                                     const juce::MouseWheelDetails& wheel)
{
    attachment.beginGesture();
    setNorm (norm + wheel.deltaY * 0.35f, true);
    attachment.endGesture();
    apvts.copyState();
}

void CalibratedKnob::mouseEnter (const juce::MouseEvent&) { hover = true; repaint(); }
void CalibratedKnob::mouseExit (const juce::MouseEvent&)  { hover = false; repaint(); }
} // namespace gk
