#include "about_overlay.h"
#include "ui_theme.h"
#include "BinaryData.h"

namespace gk
{
namespace
{
juce::Rectangle<float> closeButtonRect (juce::Rectangle<float> card, float s)
{
    juce::Rectangle<float> r (92.0f * s, 24.0f * s);
    r.setCentre ({ card.getCentreX(), card.getBottom() - 24.0f * s });
    return r;
}
} // namespace

AboutOverlay::AboutOverlay()
{
    setAlwaysOnTop (true);
    setVisible (false);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
}

juce::Rectangle<int> AboutOverlay::cardBounds() const
{
    const int w = juce::jlimit (560, 700, (int) ((float) getWidth() * 0.66f));
    const int h = juce::jlimit (400, 500, (int) ((float) getHeight() * 0.66f));
    return juce::Rectangle<int> (w, h).withCentre (getLocalBounds().getCentre());
}

void AboutOverlay::paint (juce::Graphics& g)
{
    g.setColour (juce::Colours::black.withAlpha (0.66f));
    g.fillAll();

    const auto card = cardBounds().toFloat();
    g.setColour (juce::Colour (0xf21b1712));
    g.fillRoundedRectangle (card, 8.0f);
    g.setColour (theme::gold().withAlpha (0.7f));
    g.drawRoundedRectangle (card.reduced (0.5f), 8.0f, 1.2f);
    g.setColour (theme::gold().withAlpha (0.28f));
    g.drawRoundedRectangle (card.reduced (6.5f), 5.0f, 0.8f);

    const float s = juce::jmax (0.8f, card.getWidth() / 640.0f);
    auto area = card.reduced (22.0f * s, 16.0f * s);

    // --- banner ----------------------------------------------------------
    const auto bannerImg = juce::ImageFileFormat::loadFrom (BinaryData::about_banner_jpg,
                                                            (size_t) BinaryData::about_banner_jpgSize);
    juce::Rectangle<float> banner (area.getWidth(), 170.0f * s * (area.getWidth() / 620.0f));
    banner.setPosition (area.getX(), area.getY());
    if (bannerImg.isValid())
    {
        g.setColour (juce::Colours::white);   // image blits use the brush alpha
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImage (bannerImg, banner, juce::RectanglePlacement::stretchToFit, false);
    }
    g.setColour (theme::gold().withAlpha (0.7f));
    g.drawRect (banner, 1.0f);
    area.removeFromTop (banner.getHeight() + 8.0f * s);

    // --- title -----------------------------------------------------------
    g.setColour (theme::parchmentGold());
    g.setFont (theme::displayFont (25.0f * s));
    g.drawFittedText ("THE GLITCH KNIGHT",
                      area.removeFromTop (30.0f * s).toNearestInt(),
                      juce::Justification::centred, 1);

    g.setColour (theme::goldMuted());
    g.setFont (theme::boldFont (10.5f * s));
    g.drawFittedText (juce::String::fromUTF8 ("v1.0.0  \xc2\xb7  FEDOROV AUDIO"),
                      area.removeFromTop (15.0f * s).toNearestInt(),
                      juce::Justification::centred, 1);

    area.removeFromTop (4.0f * s);
    g.setColour (theme::divider());
    g.fillRect (area.removeFromTop (1.0f));

    // --- legend ----------------------------------------------------------
    area.removeFromTop (7.0f * s);
    g.setColour (theme::parchment());
    g.setFont (theme::bodyFont (12.2f * s));
    const juce::String legend = juce::String::fromUTF8 (
        "A low-born knight of the Order of Drop E fell under the curse of the "
        "Alchemical Anvil. His steel plate began to splinter the guitar signal "
        "into dissonant shards and stutter-loops long before it reached the "
        "furnace of the high-gain amp. The court alchemists called it a defect. "
        "The knight called it tone.");
    g.drawFittedText (legend, area.removeFromTop (76.0f * s).toNearestInt(),
                      juce::Justification::centred, 5, 0.92f);

    area.removeFromTop (4.0f * s);
    g.setColour (theme::goldMuted());
    g.setFont (theme::bodyFont (10.4f * s));
    const juce::String tech = juce::String::fromUTF8 ("Pre-Amp DI Signal Mutator  \xc2\xb7  5 Orders  \xc2\xb7  BACF-SOLA / Niemitalo Hilbert / Thiran Karplus-Strong / SPL-DET\nAuthor: Maxim Fedorov  \xc2\xb7  License: GNU GPLv3  \xc2\xb7  JUCE 7.0.12");
    g.drawFittedText (tech, area.removeFromTop (38.0f * s).toNearestInt(),
                      juce::Justification::centred, 3, 0.9f);

    // --- close button ----------------------------------------------------
    const auto close = closeButtonRect (card, s);
    const bool hoverClose = close.contains (getMouseXYRelative().toFloat());
    g.setColour (hoverClose ? theme::activeFill() : theme::barButton());
    g.fillRoundedRectangle (close, 3.0f);
    g.setColour (theme::barOutline());
    g.drawRoundedRectangle (close, 3.0f, 1.0f);
    g.setColour (theme::parchmentGold());
    g.setFont (theme::boldFont (10.0f * s));
    g.drawText ("[ CLOSE ]", close, juce::Justification::centred, false);
}

void AboutOverlay::resized() {}

void AboutOverlay::mouseDown (const juce::MouseEvent& e)
{
    mouseDownInsideCard = cardBounds().contains (e.getPosition());
}

void AboutOverlay::mouseUp (const juce::MouseEvent& e)
{
    const auto card = cardBounds().toFloat();
    const float s = juce::jmax (0.8f, card.getWidth() / 640.0f);
    const auto close = closeButtonRect (card, s);
    const bool inside = cardBounds().contains (e.getPosition());
    if (! inside || close.contains (e.position))
        if (onDismiss)
            onDismiss();
}

void AboutOverlay::mouseMove (const juce::MouseEvent&)
{
    repaint();
}
} // namespace gk
