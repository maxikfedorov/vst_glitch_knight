#include "toggle_switch_3way.h"
#include "midi_cc_router.h"
#include "ui_theme.h"

namespace gk
{
ToggleSwitch3Way::ToggleSwitch3Way (juce::AudioProcessorValueTreeState& state,
                                    const ControlSpec& spec,
                                    SpriteMipCache& cache,
                                    MidiCcRouter* midiRouter)
    : apvts (state),
      attachment (*state.getParameter (spec.id),
                  [this] (float v)
                  {
                      // ParameterAttachment delivers the DENORMALISED index.
                      index = juce::jlimit (0, 2, juce::roundToInt (v));
                      repaint();
                  },
                  state.undoManager),
      mips (cache),
      router (midiRouter),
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
    juce::ignoreUnused (x, y);
    return true;   // includes the extended caption strip on the right
}

void ToggleSwitch3Way::paint (juce::Graphics& g)
{
    const float side = (float) getHeight();
    const float psf = juce::jmax (1.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
    auto sprite = mips.get (spriteFor (index), side, psf, 2.0f);
    if (sprite.isValid())
    {
        const auto dst = juce::Rectangle<float> (side, side).withCentre ({ side * 0.5f, side * 0.5f });
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImage (sprite, dst);
    }
}

void ToggleSwitch3Way::setIndex (int newIndex, bool complete)
{
    newIndex = juce::jlimit (0, 2, newIndex);
    if (complete)
        attachment.setValueAsCompleteGesture ((float) newIndex);
    else
        attachment.setValueAsPartOfGesture ((float) newIndex);
}

void ToggleSwitch3Way::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu() && router != nullptr)
    {
        const int idx = router->getParamIndexForId (control.id);
        if (e.mods.isShiftDown()) router->clearParam (idx);
        else router->armLearn (idx);
        return;
    }
    const float side = (float) getHeight();
    const float localX = e.position.x;
    const float localY = e.position.y;

    const bool inLever = localX < side * 0.98f;
    const auto leverCentre = juce::Point<float> (side * 0.5f, side * 0.5f);
    const bool onNut = inLever
                       && leverCentre.getDistanceFrom (e.position) < side * 0.26f;

    int zone = localY < side / 3.0f ? 0 : (localY > side * 2.0f / 3.0f ? 2 : 1);

    if (onNut || zone == index)
        zone = (index + 1) % 3;

    attachment.beginGesture();
    setIndex (zone, false);
    attachment.endGesture();
    apvts.copyState();

    juce::ignoreUnused (extraHitWidth);
}
} // namespace gk
