#pragma once

#include <juce_graphics/juce_graphics.h>

namespace gk::draw
{
/** Directional radial shadow used under knobs (matches 4A-rev2: +2/+5 px). */
void softShadow (juce::Graphics& g, juce::Point<float> centre, float radius,
                 juce::Point<float> offset, float blurPx, float alpha);

/** Radial glow that fades to alpha = 0 at 95 % of the radius. */
void radialGlow (juce::Graphics& g, juce::Point<float> centre, float radius,
                 juce::Colour colour, float peakAlpha);
} // namespace gk::draw
