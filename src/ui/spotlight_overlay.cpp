#include "spotlight_overlay.h"

namespace gk
{
SpotlightOverlay::SpotlightOverlay (const AdvancedLayout& l, int tabIndex)
    : layout (l), tab (tabIndex)
{
    setInterceptsMouseClicks (false, false);
}

void SpotlightOverlay::paint (juce::Graphics& g)
{
    const auto drawer = layout.getDrawerBounds();
    const float top = layout.getSpotlightTop() * scale;
    const float bottom = drawer.getY() * scale;
    if (bottom <= top)
        return;

    juce::Path veil;
    veil.setUsingNonZeroWinding (false);
    veil.addRectangle (0.0f, top, (float) getWidth(), bottom - top);
    const auto& spec = layout.getTab (tab);
    const float r = layout.getSpotlightHoleRadius() * scale;
    for (const auto& id : spec.spotlight)
    {
        const auto c = layout.getTopKnobCentre (id) * scale;
        veil.addEllipse (juce::Rectangle<float> (r * 2.0f, r * 2.0f).withCentre (c));
    }

    g.setColour (juce::Colour (0xff0d0b09).withAlpha (layout.getSpotlightAlpha()));
    g.fillPath (veil);
}
} // namespace gk
