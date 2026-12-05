#include "plugin_editor.h"
#include "plugin_processor.h"
#include "BinaryData.h"

namespace gk
{
GlitchKnightEditor::GlitchKnightEditor (GlitchKnightProcessor& p)
    : AudioProcessorEditor (&p), processor (p)
{
    bodyImage = juce::ImageFileFormat::loadFrom (BinaryData::pedal_body_png,
                                                  (size_t) BinaryData::pedal_body_pngSize);

    setOpaque (true);
    setConstrainer (nullptr);
    setResizable (false, false); // last policy call, see AGENTS.md
    setSize (baseWidth, baseHeight);
    jassert (! isResizable());
}

void GlitchKnightEditor::setUiScale (float scale)
{
    const auto s = juce::jlimit (0.85f, 1.50f, scale);
    setSize (juce::roundToInt ((float) baseWidth * s),
             juce::roundToInt ((float) baseHeight * s));
}

void GlitchKnightEditor::paint (juce::Graphics& g)
{
    g.fillAll (juce::Colour (0xff16130f));

    auto area = getLocalBounds().toFloat();
    const float pad = 6.0f;
    area = area.reduced (pad);

    if (bodyImage.isValid())
    {
        const auto src = bodyImage.getBounds().toFloat();
        const auto scale = juce::jmin (area.getWidth() / src.getWidth(),
                                       area.getHeight() / src.getHeight());
        const auto w = src.getWidth() * scale;
        const auto h = src.getHeight() * scale;
        juce::Rectangle<float> dst ((area.getWidth() - w) * 0.5f + area.getX(),
                                    (area.getHeight() - h) * 0.5f + area.getY(), w, h);
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImage (bodyImage, dst);
    }
    else
    {
        g.setColour (juce::Colour (0xff7a6a4a));
        g.drawRect (area, 2.0f);
        g.drawText ("pedal_body.png missing", area, juce::Justification::centred);
    }

    // Placeholder system bar.
    auto bar = getLocalBounds().removeFromTop (juce::roundToInt (34.0f * (float) getWidth() / (float) baseWidth));
    g.setColour (juce::Colour (0xcc120f0b));
    g.fillRect (bar);
    g.setColour (juce::Colour (0xffe6cf8b));
    g.setFont (juce::Font (juce::jmax (12.0f, (float) bar.getHeight() * 0.46f)));
    g.drawText ("FEDOROV / GLITCH KNIGHT", bar.reduced (12, 0),
                juce::Justification::centredLeft, true);
    g.setFont (juce::Font (juce::jmax (10.0f, (float) bar.getHeight() * 0.38f)));
    g.drawText ("v" + juce::String (GlitchKnightProcessor::pluginVersion),
                bar.reduced (12, 0), juce::Justification::centredRight, true);
}
} // namespace gk
