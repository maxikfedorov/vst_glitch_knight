#include "footswitch_button.h"
#include "midi_cc_router.h"
#include "ui_theme.h"
#include "ui_drawing.h"

namespace gk
{
FootswitchButton::FootswitchButton (juce::AudioProcessorValueTreeState& state,
                                    const ControlSpec& spec,
                                    SpriteMipCache& cache,
                                    bool latchAlways,
                                    const juce::String& latchParamId,
                                    MidiCcRouter* midiRouter)
    : apvts (state),
      attachment (*state.getParameter (spec.id),
                  [this] (float v)
                  {
                      paramOn = v > 0.5f;
                      updateTarget();
                      repaint();
                  },
                  state.undoManager),
      mips (cache),
      router (midiRouter),
      control (spec),
      alwaysLatch (latchAlways)
{
    param = apvts.getParameter (control.id);
    if (latchParamId.isNotEmpty())
        latchParam = apvts.getParameter (latchParamId);

    setTooltip (control.label + (alwaysLatch ? " (latch)" : " (momentary / latch)"));
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
    lastMs = juce::Time::getMillisecondCounterHiRes();
}

bool FootswitchButton::isLatchMode() const
{
    if (alwaysLatch)
        return true;
    if (latchParam != nullptr)
        return latchParam->getValue() > 0.5f;
    return false;
}

bool FootswitchButton::hitTest (int x, int y)
{
    const auto c = getLocalBounds().toFloat().getCentre();
    const float r = (float) juce::jmin (getWidth(), getHeight()) * 0.46f;
    return c.getDistanceFrom ({ (float) x, (float) y }) <= r;
}

void FootswitchButton::updateTarget()
{
    const bool on = useSnapshotState ? snapshotPressed : (paramOn || mouseHeld);
    targetPress = on ? 1.0f : 0.0f;
    if (! isTimerRunning())
    {
        lastMs = juce::Time::getMillisecondCounterHiRes();
        startTimerHz (60);
    }
}

void FootswitchButton::timerCallback()
{
    const double now = juce::Time::getMillisecondCounterHiRes();
    const double dt = juce::jmax (0.0, (now - lastMs) / 1000.0);
    lastMs = now;

    const float duration = targetPress > press ? 0.055f : 0.090f;
    const float step = (float) (dt / duration);
    if (press < targetPress)
        press = juce::jmin (targetPress, press + step);
    else if (press > targetPress)
        press = juce::jmax (targetPress, press - step);

    repaint();

    if (std::abs (press - targetPress) < 1.0e-4f)
    {
        press = targetPress;
        stopTimer();
    }
}

void FootswitchButton::paint (juce::Graphics& g)
{
    const float side = (float) juce::jmin (getWidth(), getHeight());
    const auto centre = getLocalBounds().toFloat().getCentre();

    const float baseVisual = side * control.spriteFraction;
    const float buttonSprite = baseVisual * control.buttonToBaseRatio
                               / juce::jmax (0.1f, control.buttonCover);

    const float psf = juce::jmax (1.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
    auto base = mips.get ("fs_base.png", side, psf, 2.0f);
    if (base.isValid())
    {
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImage (base, juce::Rectangle<float> (side, side).withCentre (centre));
    }

    const float t = juce::jlimit (0.0f, 1.0f, press);
    const float scale = 1.0f - 0.045f * t;      // 1.00 -> 0.955
    const float dy = 1.1f * t * designScale;

    const float buttonVisual = baseVisual * control.buttonToBaseRatio;

    // Dark-steel backing ring between the base well and the cap: guarantees
    // there is never a black hole visible while the cap travels down.
    {
        const float ringR = buttonVisual * 0.545f;
        juce::ColourGradient steel (juce::Colour (0xff6a6862), centre.x, centre.y - ringR,
                                    juce::Colour (0xff211f1b), centre.x, centre.y + ringR, false);
        steel.addColour (0.55, juce::Colour (0xff3a3833));
        g.setGradientFill (steel);
        g.fillEllipse (juce::Rectangle<float> (ringR * 2.0f, ringR * 2.0f)
                           .withCentre ({ centre.x, centre.y + dy * 0.5f }));
    }

    // Shadow under the cap collapses with the press.
    const float shadowRadius = (8.0f - 4.0f * t) * designScale + buttonSprite * 0.25f;
    const float shadowAlpha = 0.30f - 0.10f * t;
    draw::softShadow (g, centre, shadowRadius * 0.5f,
                      { (2.0f - 1.0f * t) * designScale, (5.0f - 2.0f * t) * designScale },
                      shadowRadius * 0.5f, shadowAlpha);

    auto button = mips.get ("fs_button.png", buttonSprite, psf, 2.0f);
    if (button.isValid())
    {
        const float w = (float) button.getWidth();
        const float h = (float) button.getHeight();
        const float k = buttonSprite / w;
        auto transform = juce::AffineTransform::translation (-w * 0.5f, -h * 0.5f)
                             .scaled (k, k)
                             .scaled (scale, scale)
                             .translated (centre.x, centre.y + dy);
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImageTransformed (button, transform, false);

        if (t > 0.001f)
        {
            const float r = buttonVisual * 0.5f * scale;
            g.setColour (juce::Colours::black.withAlpha (0.16f * t));
            g.fillEllipse (juce::Rectangle<float> (r * 2.0f, r * 2.0f)
                               .withCentre ({ centre.x, centre.y + dy }));

            // Inner rim shading (metal, not a black hole).
            g.setColour (juce::Colour (0xff2a2722).withAlpha (0.30f * t));
            g.drawEllipse (juce::Rectangle<float> (r * 1.86f, r * 1.86f)
                               .withCentre ({ centre.x, centre.y + dy }), 2.0f * designScale);

            g.setColour (juce::Colours::white.withAlpha (0.06f * (1.0f - t)));
            g.drawEllipse (juce::Rectangle<float> (r * 2.0f, r * 2.0f)
                               .withCentre ({ centre.x, centre.y + dy }), 1.0f);
        }
    }
}

void FootswitchButton::setParam (bool on, bool complete)
{
    if (param == nullptr)
        return;
    const float v = param->convertTo0to1 (on ? 1.0f : 0.0f);
    if (complete)
        attachment.setValueAsCompleteGesture (v);
    else
        attachment.setValueAsPartOfGesture (v);
}

void FootswitchButton::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu() && router != nullptr)
    {
        const int idx = router->getParamIndexForId (control.id);
        if (e.mods.isShiftDown()) router->clearParam (idx);
        else router->armLearn (idx);
        return;
    }
    useSnapshotState = false;
    mouseHeld = true;
    if (! gestureOpen)
    {
        attachment.beginGesture();
        gestureOpen = true;
    }
    if (! isLatchMode() && ! paramOn)
        setParam (true, false);
    updateTarget();
}

void FootswitchButton::mouseUp (const juce::MouseEvent&)
{
    if (! mouseHeld)
        return;

    mouseHeld = false;
    if (isLatchMode())
        setParam (! paramOn, false);
    else
        setParam (false, false);

    if (gestureOpen)
    {
        attachment.endGesture();
        apvts.copyState();
        gestureOpen = false;
    }
    updateTarget();
    repaint();
}

void FootswitchButton::mouseExit (const juce::MouseEvent&)
{
    if (mouseHeld)
    {
        mouseHeld = false;
        if (! isLatchMode())
            setParam (false, false);
        if (gestureOpen)
        {
            attachment.endGesture();
            apvts.copyState();
            gestureOpen = false;
        }
        updateTarget();
    }
}

void FootswitchButton::snapAnimationToTarget()
{
    stopTimer();
    press = targetPress;
    repaint();
}

void FootswitchButton::setPressedForSnapshot (bool pressed)
{
    useSnapshotState = true;
    snapshotPressed = pressed;
    updateTarget();
    snapAnimationToTarget();
}
} // namespace gk
