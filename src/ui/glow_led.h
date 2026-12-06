#pragma once

#include <juce_gui_basics/juce_gui_basics.h>

namespace gk
{
/** Photo-glass LED with a wide isotropic halo.

    The component is 3.0 * r_lens in radius (6r square) but hitTest stays on
    the lens radius. OFF shows a dark glass lens with a thin rim; ON draws a
    bright core plus a radial halo that fades to alpha = 0 at 95 % of the
    bounds, so no square edge can ever appear.
*/
class GlowLed : public juce::Component
{
public:
    GlowLed (juce::Colour onColour, juce::Colour coreColour, juce::Colour offTint = {});

    void setOn (bool shouldBeOn);
    bool isOn() const noexcept { return on; }

    void setDesignScale (float scale) { repaint(); juce::ignoreUnused (scale); }
    void setLensRadiusFraction (float fraction) { lensFraction = fraction; repaint(); }

    void paint (juce::Graphics&) override;
    bool hitTest (int x, int y) override;

private:
    juce::Colour onColour, coreColour;
    float lensFraction = 1.0f / 3.0f;   // r_lens = 1/3 of the component half-size
    bool on = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (GlowLed)
};
} // namespace gk
