#pragma once

#include <juce_gui_basics/juce_gui_basics.h>

namespace gk
{
class GlitchKnightProcessor;

/** Vector-only Alchemical Signal Scroll (5 modes) with live lock-free
    telemetry and clickable ORDER pills on Scroll III.
*/
class AlchemicalScroll : public juce::Component,
                         private juce::Timer
{
public:
    AlchemicalScroll (GlitchKnightProcessor&, const juce::String& title,
                      const juce::String& caption, int tabIndex);
    ~AlchemicalScroll() override = default;

    void paint (juce::Graphics&) override;
    void mouseDown (const juce::MouseEvent&) override;

    void setDesignScale (float s) { scale = s; repaint(); }
    void setMode (int tabIndex) { tab = tabIndex; repaint(); }
    void setHeader (const juce::String& t, const juce::String& c)
    {
        title = t; caption = c; repaint();
    }
    void refreshFromState() { repaint(); }

    static constexpr int baseWidth = 304;
    static constexpr int baseHeight = 314;

private:
    void timerCallback() override;
    void drawFrame (juce::Graphics&, juce::Rectangle<float>);
    void drawGrid (juce::Graphics&);
    void drawVoxPrima (juce::Graphics&);
    void drawFilumTemporis (juce::Graphics&);
    void drawSigillum (juce::Graphics&);
    void drawClypeus (juce::Graphics&);
    void drawRosa (juce::Graphics&);
    void drawOrderPills (juce::Graphics&);
    void drawSigil (juce::Graphics&, int order, juce::Point<float> centre, float radius);
    juce::String orderTitle (int order) const;

    GlitchKnightProcessor& processor;
    juce::String title, caption;
    int tab = 0;
    float scale = 1.0f;
    int lastRevision = -1;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AlchemicalScroll)
};
} // namespace gk
