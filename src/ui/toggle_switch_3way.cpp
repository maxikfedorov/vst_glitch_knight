#include "toggle_switch_3way.h"
#include "ui_theme.h"

namespace gk
{
ToggleSwitch3Way::ToggleSwitch3Way (juce::AudioProcessorValueTreeState& state,
                                    const ControlSpec& spec,
                                    SpriteMipCache& cache)
    : apvts (state),
      attachment (*state.getParameter (spec.id),
                  [this] (float v)
                  {
                      index = juce::jlimit (0, 2, juce::roundToInt (v * 2.0f));
                      repaint();
                  }),
      mips (cache),
      control (spec)
{
    setTooltip ("INSTINCT: CONSTANT / TAIL / STRIKE");
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
}

juce::String ToggleSwitch3Way::spriteFor (int value) const
{
    switch (value)
    {
        case 0:  return "sw_up.png";
        case 2:  return "sw_down.png";
        default: return "sw_center.png";
    }
}

bool ToggleSwitch3Way::hitTest (int x, int y)
{
    const auto c = getLocalBounds().toFloat().getCentre();
    const float r = (float) juce::jmin (getWidth(), getHeight()) * 0.42f;
    return c.getDistanceFrom ({ (float) x, (float) y }) <= r;
}

void ToggleSwitch3Way::paint (juce::Graphics& g)
{
    const float side = (float) juce::jmin (getWidth(), getHeight());
    const float psf = juce::jmax (1.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
    auto sprite = mips.get (spriteFor (index), side * 1.35f, psf);
    if (sprite.isValid())
    {
        const auto dst = juce::Rectangle<float> (side, side)
                             .withCentre (getLocalBounds().toFloat().getCentre());
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImage (sprite, dst);
    }
}

void ToggleSwitch3Way::setIndex (int newIndex, bool complete)
{
    newIndex = juce::jlimit (0, 2, newIndex);
    const float normalised = (float) newIndex / 2.0f;
    if (complete)
        attachment.setValueAsCompleteGesture (normalised);
    else
        attachment.setValueAsPartOfGesture (normalised);
}

void ToggleSwitch3Way::mouseDown (const juce::MouseEvent& e)
{
    dragging = true;
    dragStartIndex = index;
    attachment.beginGesture();

    // Clicking the top / centre / bottom third selects that position.
    const float rel = (float) e.y / juce::jmax (1.0f, (float) getHeight());
    const int clicked = rel < 0.34f ? 0 : (rel > 0.66f ? 2 : 1);
    setIndex (clicked, false);
    dragStartIndex = clicked;
}

void ToggleSwitch3Way::mouseDrag (const juce::MouseEvent& e)
{
    const float dy = (float) (e.getMouseDownY() - e.y);
    const int step = (int) std::floor (std::abs (dy) / (20.0f * juce::jmax (0.6f, designScale)));
    if (step > 0)
        setIndex (dragStartIndex + (dy > 0.0f ? step : -step), false);
}

void ToggleSwitch3Way::mouseUp (const juce::MouseEvent&)
{
    if (dragging)
    {
        dragging = false;
        attachment.endGesture();
    }
}

void ToggleSwitch3Way::mouseWheelMove (const juce::MouseEvent&,
                                       const juce::MouseWheelDetails& wheel)
{
    attachment.beginGesture();
    setIndex (index + (wheel.deltaY > 0.0f ? -1 : 1), false);
    attachment.endGesture();
}
} // namespace gk
