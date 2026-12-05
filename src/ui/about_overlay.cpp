#include "about_overlay.h"
#include "ui_theme.h"

namespace gk
{
AboutOverlay::AboutOverlay()
{
    setAlwaysOnTop (true);
    setVisible (false);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
}

juce::Rectangle<int> AboutOverlay::cardBounds() const
{
    const int w = juce::jlimit (360, 520, (int) ((float) getWidth() * 0.52f));
    const int h = juce::jlimit (240, 330, (int) ((float) getHeight() * 0.46f));
    return juce::Rectangle<int> (w, h).withCentre (getLocalBounds().getCentre());
}

void AboutOverlay::paint (juce::Graphics& g)
{
    g.setColour (juce::Colours::black.withAlpha (0.62f));
    g.fillAll();

    const auto card = cardBounds().toFloat();
    g.setColour (juce::Colour (0xf21b1712));
    g.fillRoundedRectangle (card, 8.0f);
    g.setColour (theme::gold().withAlpha (0.65f));
    g.drawRoundedRectangle (card.reduced (0.5f), 8.0f, 1.2f);
    g.setColour (theme::gold().withAlpha (0.25f));
    g.drawRoundedRectangle (card.reduced (5.5f), 5.0f, 0.8f);

    auto area = card.reduced (26.0f, 20.0f);
    const float s = juce::jmax (0.8f, (float) card.getWidth() / 470.0f);

    g.setColour (theme::parchmentGold());
    g.setFont (theme::displayFont (26.0f * s));
    g.drawFittedText ("GLITCH KNIGHT", area.removeFromTop (38.0f * s).toNearestInt(),
                      juce::Justification::centred, 1);

    g.setColour (theme::goldMuted());
    g.setFont (theme::bodyFont (14.0f * s));
    g.drawFittedText ("Pre-Amp DI Signal Mutator", area.removeFromTop (22.0f * s).toNearestInt(),
                      juce::Justification::centred, 1);

    g.setColour (theme::divider());
    g.fillRect (area.removeFromTop (1.0f));

    area.removeFromTop (10.0f * s);
    g.setColour (theme::parchment());
    g.setFont (theme::bodyFont (13.5f * s));
    const juce::String lines =
        juce::String::fromUTF8 ("v0.4.0  \xc2\xb7  FEDOROV\n\n")
        + juce::String::fromUTF8 ("DI \xe2\x86\x92 Temporal \xe2\x86\x92 Harmonic Mutator \xe2\x86\x92 Amp-Prep \xe2\x86\x92 Safety\n")
        + juce::String::fromUTF8 ("Licensed under GNU GPLv3  \xc2\xb7  JUCE 7.0.12");
    g.drawFittedText (lines, area.removeFromTop (84.0f * s).toNearestInt(),
                      juce::Justification::centred, 5, 0.9f);

    // Close cross in the top-right corner.
    const auto closeR = juce::Rectangle<float> (22.0f * s, 22.0f * s)
                            .withCentre ({ card.getRight() - 20.0f * s, card.getY() + 20.0f * s });
    g.setColour (theme::parchmentGold().withAlpha (0.85f));
    g.drawLine (closeR.getX(), closeR.getY(), closeR.getRight(), closeR.getBottom(), 1.4f);
    g.drawLine (closeR.getRight(), closeR.getY(), closeR.getX(), closeR.getBottom(), 1.4f);
}

void AboutOverlay::resized() {}

void AboutOverlay::mouseDown (const juce::MouseEvent& e)
{
    mouseDownInsideCard = cardBounds().contains (e.getPosition());
}

void AboutOverlay::mouseUp (const juce::MouseEvent& e)
{
    const bool inside = cardBounds().contains (e.getPosition());
    // Clicking outside the card or on the close cross dismisses the overlay.
    const auto card = cardBounds().toFloat();
    const float s = juce::jmax (0.8f, card.getWidth() / 470.0f);
    const auto closeR = juce::Rectangle<float> (26.0f * s, 26.0f * s)
                            .withCentre ({ card.getRight() - 20.0f * s, card.getY() + 20.0f * s });
    if (! inside || closeR.contains (e.position))
        if (onDismiss)
            onDismiss();
}
} // namespace gk
