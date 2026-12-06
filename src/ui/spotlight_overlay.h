#pragma once

#include <juce_gui_basics/juce_gui_basics.h>
#include "advanced_layout.h"

namespace gk
{
class GlitchKnightProcessor;

/** Even-odd veil over the upper pedal area with circular cut-outs around the
    top macro knobs linked to the active Advanced tab.
*/
class SpotlightOverlay : public juce::Component
{
public:
    SpotlightOverlay (const AdvancedLayout&, int tabIndex = 0);

    void paint (juce::Graphics&) override;
    void setActiveTab (int index) { tab = index; repaint(); }
    void setDesignScale (float s) { scale = s; repaint(); }

private:
    const AdvancedLayout& layout;
    int tab = 0;
    float scale = 1.0f;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (SpotlightOverlay)
};
} // namespace gk
