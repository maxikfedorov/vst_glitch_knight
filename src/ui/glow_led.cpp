#include "glow_led.h"
#include "ui_drawing.h"

namespace gk
{
GlowLed::GlowLed (juce::Colour colour, juce::Colour core, juce::Colour offTint)
    : onColour (colour), coreColour (core)
{
    juce::ignoreUnused (offTint);
    setInterceptsMouseClicks (false, false);
}

void GlowLed::setOn (bool shouldBeOn)
{
    if (on != shouldBeOn)
    {
        on = shouldBeOn;
        repaint();
    }
}

bool GlowLed::hitTest (int x, int y)
{
    const auto c = getLocalBounds().toFloat().getCentre();
    const float side = (float) juce::jmin (getWidth(), getHeight());
    const float rLens = side * 0.5f * lensFraction;
    return c.getDistanceFrom ({ (float) x, (float) y }) <= rLens;
}

void GlowLed::paint (juce::Graphics& g)
{
    const auto centre = getLocalBounds().toFloat().getCentre();
    const float side = (float) juce::jmin (getWidth(), getHeight());
    const float rLens = side * 0.5f * lensFraction;

    if (on)
    {
        draw::radialGlow (g, centre, side * 0.5f, onColour, 0.42f);

        // Bright core
        juce::ColourGradient core (coreColour.withAlpha (0.98f), centre.x, centre.y,
                                   onColour.withAlpha (0.55f), centre.x + rLens, centre.y, true);
        core.addColour (0.55, onColour.withAlpha (0.9f));
        core.addColour (1.0, onColour.withAlpha (0.35f));
        g.setGradientFill (core);
        g.fillEllipse (juce::Rectangle<float> (rLens * 2.0f, rLens * 2.0f).withCentre (centre));
    }
    else
    {
        // Dark glass lens (the plate already carries the recess).
        juce::ColourGradient glass (juce::Colour (0xff1d1913), centre.x, centre.y - rLens,
                                    juce::Colour (0xff070605), centre.x, centre.y + rLens, false);
        g.setGradientFill (glass);
        g.fillEllipse (juce::Rectangle<float> (rLens * 2.0f, rLens * 2.0f).withCentre (centre));
    }

    g.setColour (juce::Colour (0x66e8d5aa));
    g.drawEllipse (juce::Rectangle<float> (rLens * 2.0f, rLens * 2.0f).withCentre (centre),
                   0.9f);
}
} // namespace gk
