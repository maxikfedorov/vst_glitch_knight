#pragma once

#include <juce_gui_basics/juce_gui_basics.h>

namespace gk
{
/** Semi-transparent medieval About card, opened from the brand in the top bar. */
class AboutOverlay : public juce::Component
{
public:
    AboutOverlay();
    void paint (juce::Graphics&) override;
    void resized() override;
    void mouseDown (const juce::MouseEvent&) override;
    void mouseUp (const juce::MouseEvent&) override;
    void mouseMove (const juce::MouseEvent&) override;

    std::function<void()> onDismiss;

private:
    juce::Rectangle<int> cardBounds() const;
    bool mouseDownInsideCard = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AboutOverlay)
};
} // namespace gk
