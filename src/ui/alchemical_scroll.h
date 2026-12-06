#pragma once

#include <juce_gui_basics/juce_gui_basics.h>
#include <array>

namespace gk
{
class GlitchKnightProcessor;

/** Bohemian grimoire scroll: nine embedded miniatures, one per tab / Order.
    All JPEGs are decoded once outside paint() and drawn into a strict 1:1
    frame. Repaints happen only on tab or CORE_ORDER changes.
*/
class AlchemicalScroll : public juce::Component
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
    void refreshFromState();

    static constexpr int baseWidth = 304;
    static constexpr int baseHeight = 314;

private:
    void loadImages();
    void drawFrame (juce::Graphics&, juce::Rectangle<float>);
    void drawOrderPills (juce::Graphics&);
    const juce::Image& imageForState (int tabIndex, int order) const;
    juce::String orderTitle (int order) const;
    juce::String orderRoman (int order) const;
    int currentOrder() const;

    GlitchKnightProcessor& processor;
    juce::String title, caption;
    int tab = 0;
    int lastOrder = -1;
    float scale = 1.0f;
    std::array<juce::Image, 9> images;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AlchemicalScroll)
};
} // namespace gk
