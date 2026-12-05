#include "ui_drawing.h"

namespace gk::draw
{
void softShadow (juce::Graphics& g, juce::Point<float> centre, float radius,
                 juce::Point<float> offset, float blurPx, float alpha)
{
    const int steps = 14;
    const auto c = centre + offset;
    for (int i = steps; i >= 1; --i)
    {
        const float t = (float) i / (float) steps;
        const float r = radius + blurPx * t;
        const float a = alpha * (1.0f - t) * (1.0f - t) * 0.32f;
        if (a <= 0.0f)
            continue;
        g.setColour (juce::Colours::black.withAlpha (a));
        g.fillEllipse (juce::Rectangle<float> (r * 2.0f, r * 2.0f).withCentre (c));
    }
    // JUCE multiplies blitted images by the current brush alpha; restore an
    // opaque brush so callers can draw sprites right after a shadow.
    g.setColour (juce::Colours::white);
}

void radialGlow (juce::Graphics& g, juce::Point<float> centre, float radius,
                 juce::Colour colour, float peakAlpha)
{
    const auto outer = radius;
    // Radial gradient (isRadial = true) keeps the halo perfectly isotropic.
    juce::ColourGradient grad (colour.withAlpha (peakAlpha), centre.x, centre.y,
                               colour.withAlpha (0.0f), centre.x + outer, centre.y, true);
    grad.addColour (0.35, colour.withAlpha (peakAlpha * 0.62f));
    grad.addColour (0.70, colour.withAlpha (peakAlpha * 0.18f));
    grad.addColour (0.90, colour.withAlpha (peakAlpha * 0.035f));
    grad.addColour (0.95, colour.withAlpha (0.0f));
    g.setGradientFill (grad);
    g.fillEllipse (juce::Rectangle<float> (outer * 2.0f, outer * 2.0f).withCentre (centre));
}
} // namespace gk::draw
