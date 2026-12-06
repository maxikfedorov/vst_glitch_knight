#include "alchemical_scroll.h"
#include "plugin_processor.h"
#include "ui_theme.h"
#include "BinaryData.h"
#include <cmath>

namespace gk
{
namespace
{
const juce::Colour kGold     { 0xffe5be67 };
const juce::Colour kFrame    { 0xff6e5832 };
const juce::Colour kInk      { 0xffcbb996 };
const juce::Colour kBright   { 0xfff0c76e };
const juce::Colour kPage     { 0xff15120e };

constexpr int kPillY = 53;
constexpr int kPillH = 18;
constexpr int kPillW = 48;
constexpr int kPillGap = 8;
constexpr int kPillX = 14;

constexpr float kPageTopMutator = 80.0f;
constexpr float kPageSideMutator = 224.0f;
constexpr float kPageTopNormal = 50.0f;
constexpr float kPageSideNormal = 252.0f;
} // namespace

AlchemicalScroll::AlchemicalScroll (GlitchKnightProcessor& p, const juce::String& t,
                                    const juce::String& c, int tabIndex)
    : processor (p), title (t), caption (c), tab (tabIndex)
{
    loadImages();
    lastOrder = currentOrder();
}

void AlchemicalScroll::loadImages()
{
    images[0] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_1_input_brain_jpg, BinaryData::scroll_1_input_brain_jpgSize);
    images[1] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_2_temporal_siege_jpg, BinaryData::scroll_2_temporal_siege_jpgSize);
    images[2] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_3_order1_scream_jpg, BinaryData::scroll_3_order1_scream_jpgSize);
    images[3] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_3_order2_cyber_jpg, BinaryData::scroll_3_order2_cyber_jpgSize);
    images[4] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_3_order3_shard_jpg, BinaryData::scroll_3_order3_shard_jpgSize);
    images[5] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_3_order4_forge_jpg, BinaryData::scroll_3_order4_forge_jpgSize);
    images[6] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_3_order5_veil_jpg, BinaryData::scroll_3_order5_veil_jpgSize);
    images[7] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_4_ampprep_purge_jpg, BinaryData::scroll_4_ampprep_purge_jpgSize);
    images[8] = juce::ImageFileFormat::loadFrom (
        BinaryData::scroll_5_routing_midi_jpg, BinaryData::scroll_5_routing_midi_jpgSize);
}

int AlchemicalScroll::currentOrder() const
{
    if (auto* v = processor.getApvts().getRawParameterValue ("CORE_ORDER"))
        return juce::jlimit (0, 4, (int) std::lround (v->load()));
    return 0;
}

void AlchemicalScroll::refreshFromState()
{
    const int order = currentOrder();
    if (order != lastOrder)
    {
        lastOrder = order;
        repaint();
    }
}

juce::String AlchemicalScroll::orderTitle (int order) const
{
    static const char* const names[] = { "SCREAM", "CYBER", "SHARD", "FORGE", "VEIL" };
    return names[juce::jlimit (0, 4, order)];
}

juce::String AlchemicalScroll::orderRoman (int order) const
{
    static const char* const roman[] = { "I", "II", "III", "IV", "V" };
    return roman[juce::jlimit (0, 4, order)];
}

const juce::Image& AlchemicalScroll::imageForState (int tabIndex, int order) const
{
    static const juce::Image empty;
    if (tabIndex == 0) return images[0];
    if (tabIndex == 1) return images[1];
    if (tabIndex == 2) return images[2 + juce::jlimit (0, 4, order)];
    if (tabIndex == 3) return images[7];
    if (tabIndex == 4) return images[8];
    return empty;
}

void AlchemicalScroll::paint (juce::Graphics& g)
{
    const float s = scale;
    juce::Graphics::ScopedSaveState state (g);
    g.addTransform (juce::AffineTransform::scale (s));

    drawFrame (g, { 0.5f, 0.5f, (float) baseWidth - 1.0f, (float) baseHeight - 1.0f });

    const bool mutator = tab == 2;
    const float side = mutator ? kPageSideMutator : kPageSideNormal;
    const float top = mutator ? kPageTopMutator : kPageTopNormal;
    juce::Rectangle<float> page ((baseWidth - side) * 0.5f, top, side, side);

    if (mutator)
        drawOrderPills (g);

    // Dark recess so the miniature sits "carved" into the page.
    g.setColour (juce::Colour (0xff0d0b09));
    g.fillRect (page.expanded (2.0f));

    const auto& img = imageForState (tab, currentOrder());
    if (img.isValid())
    {
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.setColour (juce::Colours::white);
        g.drawImage (img, page, juce::RectanglePlacement::stretchToFit, false);
    }

    // Engraved inner shadow along the perimeter.
    for (int i = 0; i < 6; ++i)
    {
        g.setColour (juce::Colour (0xff0d0b09)
                         .withAlpha (0.09f * (1.0f - (float) i / 6.0f)));
        g.drawRect (page.reduced ((float) i), 1.0f);
    }

    g.setColour (kFrame);
    g.drawRect (page, 1.0f);
    g.setColour (kGold.withAlpha (0.60f));
    g.drawRect (page.reduced (1.0f), 0.6f);
}

void AlchemicalScroll::drawFrame (juce::Graphics& g, juce::Rectangle<float> r)
{
    g.setColour (juce::Colour (0xff15120e));
    g.fillRoundedRectangle (r, 6.0f);
    g.setColour (kFrame);
    g.drawRoundedRectangle (r, 6.0f, 1.2f);
    g.setColour (kGold.withAlpha (0.24f));
    g.drawRoundedRectangle (r.reduced (4.5f), 4.0f, 0.6f);

    // Heraldic corners, kept >= 12 px away from the header text.
    const float L = 10.0f, inset = 8.0f;
    juce::Path corners;
    corners.startNewSubPath (inset, inset + L); corners.lineTo (inset, inset);
    corners.lineTo (inset + L, inset);
    corners.startNewSubPath (r.getWidth() - inset - L, inset);
    corners.lineTo (r.getWidth() - inset, inset);
    corners.lineTo (r.getWidth() - inset, inset + L);
    corners.startNewSubPath (inset, r.getHeight() - inset - L);
    corners.lineTo (inset, r.getHeight() - inset);
    corners.lineTo (inset + L, r.getHeight() - inset);
    corners.startNewSubPath (r.getWidth() - inset - L, r.getHeight() - inset);
    corners.lineTo (r.getWidth() - inset, r.getHeight() - inset);
    corners.lineTo (r.getWidth() - inset, r.getHeight() - inset - L);
    g.setColour (kBright);
    g.strokePath (corners, juce::PathStrokeType (1.0f));

    g.setFont (theme::displayFont (12.8f));
    g.setColour (kGold);
    g.drawFittedText (title, 30, 12, baseWidth - 58, 15,
                      juce::Justification::centredLeft, 1, 0.86f);

    const int order = currentOrder();
    const juce::String subtitle = (tab == 2)
        ? (orderRoman (order) + ". " + orderTitle (order))
        : caption;
    g.setFont (theme::uiFont (11.0f));
    g.setColour (kInk);
    g.drawFittedText (subtitle, 30, 30, baseWidth - 58, 12,
                      juce::Justification::centredLeft, 1, 0.86f);
}

void AlchemicalScroll::drawOrderPills (juce::Graphics& g)
{
    const int order = currentOrder();
    for (int i = 0; i < 5; ++i)
    {
        juce::Rectangle<float> pill ((float) (kPillX + i * (kPillW + kPillGap)),
                                     (float) kPillY, (float) kPillW, (float) kPillH);
        const bool on = i == order;
        g.setColour (on ? kBright.withAlpha (0.20f) : juce::Colour (0xff1a1611));
        g.fillRoundedRectangle (pill, 3.0f);
        g.setColour ((on ? kBright : kGold).withAlpha (on ? 0.90f : 0.35f));
        g.drawRoundedRectangle (pill, 3.0f, 0.8f);
        g.setFont (theme::displayFont (10.5f));
        g.setColour (on ? kBright : kInk);
        g.drawText (orderRoman (i), pill, juce::Justification::centred, false);
    }
}

void AlchemicalScroll::mouseDown (const juce::MouseEvent& e)
{
    if (tab != 2)
        return;
    const auto p = e.position / juce::jmax (0.01f, scale);
    if (p.y < (float) kPillY || p.y > (float) (kPillY + kPillH))
        return;

    for (int i = 0; i < 5; ++i)
    {
        juce::Rectangle<float> pill ((float) (kPillX + i * (kPillW + kPillGap)),
                                     (float) kPillY, (float) kPillW, (float) kPillH);
        if (pill.contains (p))
        {
            if (auto* param = processor.getApvts().getParameter ("CORE_ORDER"))
            {
                processor.getUndoManager().beginNewTransaction ("Order from Scroll");
                param->beginChangeGesture();
                param->setValueNotifyingHost (param->convertTo0to1 ((float) i));
                param->endChangeGesture();
                processor.getApvts().copyState();
            }
            lastOrder = i;
            repaint();
            return;
        }
    }
}
} // namespace gk
