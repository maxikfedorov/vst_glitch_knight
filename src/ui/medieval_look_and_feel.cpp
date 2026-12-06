#include "medieval_look_and_feel.h"
#include "ui_theme.h"

namespace gk
{
MedievalLookAndFeel::MedievalLookAndFeel()
{
    setColour (juce::ResizableWindow::backgroundColourId, theme::obsidian());
    setColour (juce::PopupMenu::backgroundColourId, juce::Colour (0xf0161410));
    setColour (juce::PopupMenu::textColourId, theme::parchmentGold());
    setColour (juce::PopupMenu::highlightedBackgroundColourId, theme::activeFill());
    setColour (juce::PopupMenu::highlightedTextColourId, theme::activeText());
    setColour (juce::PopupMenu::headerTextColourId, theme::goldMuted());
    setColour (juce::ComboBox::backgroundColourId, juce::Colour (0xff1e1b17));
    setColour (juce::ComboBox::textColourId, theme::parchmentGold());
    setColour (juce::ComboBox::outlineColourId, theme::barOutline());
    setColour (juce::ComboBox::arrowColourId, theme::parchmentGold());
    setColour (juce::Label::textColourId, theme::parchmentGold());
    setColour (juce::TextButton::buttonColourId, theme::barButton());
    setColour (juce::TextButton::textColourOnId, theme::activeText());
    setColour (juce::TextButton::textColourOffId, theme::parchmentGold());
    setColour (juce::Slider::rotarySliderFillColourId, theme::gold());
    setColour (juce::Slider::rotarySliderOutlineColourId, juce::Colour (0xff3a3020));
    setColour (juce::Slider::thumbColourId, theme::activeText());
    setColour (juce::TooltipWindow::backgroundColourId, juce::Colour (0xf01a1712));
    setColour (juce::TooltipWindow::textColourId, theme::parchmentGold());
    setColour (juce::TooltipWindow::outlineColourId, theme::barOutline());
    setColour (juce::ScrollBar::thumbColourId, theme::goldMuted());
}

juce::Font MedievalLookAndFeel::getTextButtonFont (juce::TextButton&, int buttonHeight)
{
    return theme::boldFont (juce::jlimit (9.0f, 16.0f, (float) buttonHeight * 0.44f));
}

juce::Font MedievalLookAndFeel::getComboBoxFont (juce::ComboBox&)
{
    return theme::bodyFont (13.4f);
}

juce::Font MedievalLookAndFeel::getPopupMenuFont()
{
    return theme::bodyFont (13.4f);
}

void MedievalLookAndFeel::drawButtonBackground (juce::Graphics& g, juce::Button& b,
                                                const juce::Colour& backgroundColour,
                                                bool highlighted, bool down)
{
    auto area = b.getLocalBounds().toFloat().reduced (0.5f);
    const float radius = 3.0f;

    auto fill = backgroundColour;
    if (down)
        fill = fill.brighter (0.10f);
    else if (highlighted)
        fill = fill.brighter (0.05f);

    g.setColour (fill);
    g.fillRoundedRectangle (area, radius);
    g.setColour (b.getToggleState() ? theme::activeText().withAlpha (0.55f)
                                    : theme::barOutline());
    g.drawRoundedRectangle (area, radius, 1.0f);
}

void MedievalLookAndFeel::drawButtonText (juce::Graphics& g, juce::TextButton& b,
                                          bool, bool)
{
    g.setFont (getTextButtonFont (b, b.getHeight()));
    g.setColour (b.getToggleState() ? theme::activeText() : theme::parchmentGold());
    g.drawFittedText (b.getButtonText(), b.getLocalBounds().reduced (3, 0),
                      juce::Justification::centred, 1, 0.9f);
}

void MedievalLookAndFeel::drawComboBox (juce::Graphics& g, int width, int height,
                                        bool, int, int, int, int, juce::ComboBox& box)
{
    const auto area = juce::Rectangle<float> (0.5f, 0.5f, (float) width - 1.0f, (float) height - 1.0f);
    g.setColour (box.isMouseOver (true) ? theme::barButton().brighter (0.06f) : theme::barButton());
    g.fillRoundedRectangle (area, 3.0f);
    g.setColour (theme::barOutline());
    g.drawRoundedRectangle (area, 3.0f, 1.0f);

    // Chevron
    const float cx = (float) width - 11.0f;
    const float cy = (float) height * 0.5f;
    juce::Path p;
    p.startNewSubPath (cx - 3.5f, cy - 1.8f);
    p.lineTo (cx, cy + 1.9f);
    p.lineTo (cx + 3.5f, cy - 1.8f);
    g.setColour (theme::parchmentGold().withAlpha (0.85f));
    g.strokePath (p, juce::PathStrokeType (1.2f, juce::PathStrokeType::curved,
                                           juce::PathStrokeType::rounded));
}

void MedievalLookAndFeel::positionComboBoxText (juce::ComboBox& box, juce::Label& label)
{
    // TopSystemBar paints the preset name itself so it can elide with an
    // ellipsis and never collide with the dirty star or the chevron.
    label.setBounds (0, 0, 0, 0);
    label.setVisible (false);
    juce::ignoreUnused (box);
}

void MedievalLookAndFeel::drawPopupMenuBackground (juce::Graphics& g, int width, int height)
{
    const auto area = juce::Rectangle<float> (0.5f, 0.5f, (float) width - 1.0f, (float) height - 1.0f);
    g.setColour (juce::Colour (0xf0161410));
    g.fillRoundedRectangle (area, 4.0f);
    g.setColour (theme::barOutline());
    g.drawRoundedRectangle (area, 4.0f, 1.0f);
}

void MedievalLookAndFeel::drawTooltip (juce::Graphics& g, const juce::String& text,
                                       int width, int height)
{
    const auto area = juce::Rectangle<float> (0.5f, 0.5f, (float) width - 1.0f, (float) height - 1.0f);
    g.setColour (juce::Colour (0xf01a1712));
    g.fillRoundedRectangle (area, 5.0f);
    g.setColour (theme::barOutline());
    g.drawRoundedRectangle (area, 5.0f, 1.0f);
    g.setColour (theme::parchmentGold());
    g.setFont (theme::bodyFont (13.5f));
    g.drawFittedText (text, juce::Rectangle<int> (6, 3, width - 12, height - 6),
                      juce::Justification::centredLeft, 3);
}

void MedievalLookAndFeel::drawRotarySlider (juce::Graphics& g, int x, int y, int width, int height,
                                            float pos, float startAngle, float endAngle,
                                            juce::Slider&)
{
    const auto area = juce::Rectangle<int> (x, y, width, height).toFloat();
    const auto radius = juce::jmin (area.getWidth(), area.getHeight()) * 0.5f;
    const auto centre = area.getCentre();
    const float angle = startAngle + pos * (endAngle - startAngle);

    // Track
    juce::Path track;
    track.addCentredArc (centre.x, centre.y, radius - 1.0f, radius - 1.0f, 0.0f,
                         startAngle, endAngle, true);
    g.setColour (juce::Colour (0xff3a3020));
    g.strokePath (track, juce::PathStrokeType (1.4f, juce::PathStrokeType::curved,
                                               juce::PathStrokeType::rounded));

    // Value arc
    juce::Path value;
    value.addCentredArc (centre.x, centre.y, radius - 1.0f, radius - 1.0f, 0.0f,
                         startAngle, angle, true);
    g.setColour (theme::gold());
    g.strokePath (value, juce::PathStrokeType (1.8f, juce::PathStrokeType::curved,
                                               juce::PathStrokeType::rounded));

    // Cap
    const auto capR = radius * 0.52f;
    g.setColour (juce::Colour (0xff14110d));
    g.fillEllipse (juce::Rectangle<float> (capR * 2.0f, capR * 2.0f).withCentre (centre));
    g.setColour (theme::barOutline().withAlpha (0.7f));
    g.drawEllipse (juce::Rectangle<float> (capR * 2.0f, capR * 2.0f).withCentre (centre), 0.8f);

    // Pointer
    const auto tip = centre.getPointOnCircumference (capR * 0.85f, angle);
    g.setColour (theme::activeText());
    g.drawLine ({ centre, tip }, 1.4f);
}

void MedievalLookAndFeel::drawToggleButton (juce::Graphics& g, juce::ToggleButton& b,
                                            bool, bool)
{
    auto area = b.getLocalBounds().toFloat().reduced (0.5f);
    g.setColour (b.getToggleState() ? theme::activeFill() : theme::barButton());
    g.fillRoundedRectangle (area, 3.0f);
    g.setColour (b.getToggleState() ? theme::activeText() : theme::barOutline());
    g.drawRoundedRectangle (area, 3.0f, 1.0f);
    g.setFont (theme::bodyFont (13.0f));
    g.setColour (b.getToggleState() ? theme::activeText() : theme::parchmentGold());
    g.drawFittedText (b.getButtonText(), b.getLocalBounds().reduced (4, 0),
                      juce::Justification::centred, 1);
}

void MedievalLookAndFeel::drawScrollbar (juce::Graphics& g, juce::ScrollBar&, int x, int y,
                                         int width, int height, bool vertical,
                                         int thumbStart, int thumbSize, bool, bool)
{
    juce::Rectangle<int> thumb (vertical ? x : thumbStart, vertical ? thumbStart : y,
                                vertical ? width : thumbSize, vertical ? thumbSize : height);
    g.setColour (theme::goldMuted().withAlpha (0.5f));
    g.fillRoundedRectangle (thumb.toFloat(), (float) juce::jmin (width, height) * 0.5f);
}
} // namespace gk
