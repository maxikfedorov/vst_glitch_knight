#include "order_rotary_switch.h"
#include "midi_cc_router.h"
#include "ui_theme.h"
#include "ui_drawing.h"
#include <cmath>

namespace gk
{
namespace
{
float shortestDelta (float from, float to)
{
    float delta = std::fmod (to - from + 540.0f, 360.0f) - 180.0f;
    if (delta < -180.0f)
        delta += 360.0f;
    return delta;
}

int clampPosition (int p)
{
    return juce::jlimit (0, 4, p);
}
} // namespace

OrderRotarySwitch::OrderRotarySwitch (juce::AudioProcessorValueTreeState& state,
                                      const ControlSpec& spec,
                                      SpriteMipCache& cache,
                                      MidiCcRouter* midiRouter)
    : apvts (state),
      mips (cache),
      router (midiRouter),
      control (spec),
      attachment (*state.getParameter (spec.id),
                  [this] (float v)
                  {
                      // ParameterAttachment delivers a DENORMALISED choice index.
                      const int newIndex = juce::jlimit (0, 4, juce::roundToInt (v));
                      if (newIndex != index)
                      {
                          index = newIndex;
                          position = positionOfIndex (index);
                          startAnimation (LayoutData::instance().orderAngleDeg[index]);
                          updateTooltip();
                      }
                      repaint();
                  },
                  state.undoManager)
{
    param = apvts.getParameter (control.id);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
    currentAngle = targetAngle = LayoutData::instance().orderAngleDeg[juce::jlimit (0, 4, index)];
    updateTooltip();
}

int OrderRotarySwitch::positionOfIndex (int apvtsIndex)
{
    for (int p = 0; p < 5; ++p)
        if (plateOrder[p] == apvtsIndex)
            return p;
    return 0;
}

void OrderRotarySwitch::updateTooltip()
{
    static const char* names[5] = { "I. SCREAM", "II. CYBER", "III. SHARD",
                                    "IV. FORGE", "V. VEIL" };
    setTooltip (juce::String ("ORDER: ") + names[juce::jlimit (0, 4, index)]);
}

void OrderRotarySwitch::stepPositionBy (int delta)
{
    setPosition (clampPosition (position + delta), true);
}

void OrderRotarySwitch::snapAnimationToTarget()
{
    stopTimer();
    animating = false;
    currentAngle = targetAngle;
    repaint();
}

bool OrderRotarySwitch::hitTest (int x, int y)
{
    const auto c = getLocalBounds().toFloat().getCentre();
    const float r = (float) getWidth() * 0.25f * 2.3f;   // sector ring included
    return c.getDistanceFrom ({ (float) x, (float) y }) <= r;
}

void OrderRotarySwitch::paint (juce::Graphics& g)
{
    const float side = (float) juce::jmin (getWidth(), getHeight());
    const float d = side * 0.5f;
    const auto centre = getLocalBounds().toFloat().getCentre();
    const float s = designScale;

    draw::softShadow (g, centre, d * 0.5f, { 2.0f * s, 5.0f * s }, d * 0.13f, 0.53f);

    const float spriteSize = d / juce::jmax (0.1f, control.spriteFraction);
    const float psf = juce::jmax (1.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
    auto sprite = mips.get (control.sprite, spriteSize, psf, 2.0f);
    if (sprite.isValid())
    {
        const float w = (float) sprite.getWidth();
        const float h = (float) sprite.getHeight();
        const float k = spriteSize / w;
        // JUCE screen coordinates have Y down: +theta is clockwise.
        const auto transform = juce::AffineTransform::translation (-w * 0.5f, -h * 0.5f)
                                   .scaled (k, k)
                                   .translated (centre.x, centre.y)
                                   .rotated (juce::degreesToRadians (currentAngle),
                                             centre.x, centre.y);
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImageTransformed (sprite, transform, false);
    }
}

void OrderRotarySwitch::setApvtsIndex (int newIndex, bool completeGesture)
{
    newIndex = juce::jlimit (0, 4, newIndex);
    if (param == nullptr)
        return;
    const float denorm = (float) newIndex;   // choice values are 0..4
    if (completeGesture)
        attachment.setValueAsCompleteGesture (denorm);
    else
        attachment.setValueAsPartOfGesture (denorm);
}

void OrderRotarySwitch::setPosition (int newPosition, bool completeGesture)
{
    setApvtsIndex (plateOrder[clampPosition (newPosition)], completeGesture);
}

void OrderRotarySwitch::startAnimation (float target)
{
    animStartAngle = currentAngle;
    targetAngle = target;
    animStartMs = juce::Time::getMillisecondCounterHiRes();
    animating = true;
    if (! isTimerRunning())
        startTimerHz (60);
}

void OrderRotarySwitch::timerCallback()
{
    const double elapsed = juce::Time::getMillisecondCounterHiRes() - animStartMs;
    const float t = juce::jlimit (0.0f, 1.0f, (float) (elapsed / 60.0));
    const float eased = t * t * (3.0f - 2.0f * t);   // smoothstep
    currentAngle = animStartAngle + (targetAngle - animStartAngle) * eased;
    repaint();

    if (t >= 1.0f)
    {
        animating = false;
        currentAngle = targetAngle;
        stopTimer();
        repaint();
    }
}

void OrderRotarySwitch::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu() && router != nullptr)
    {
        const int idx = router->getParamIndexForId (control.id);
        if (e.mods.isShiftDown()) router->clearParam (idx);
        else router->armLearn (idx);
        return;
    }
    const auto centre = getLocalBounds().toFloat().getCentre();
    const auto v = e.position - centre;
    const float dist = v.getDistanceFromOrigin();
    const float visualR = (float) getWidth() * 0.25f;

    dragStartPos = position;
    dragged = false;
    mouseDownInCentre = dist < visualR * 0.62f;

    if (! mouseDownInCentre && dist < visualR * 2.3f)
    {
        // Click in the sector ring: jump to the nearest baked numeral.
        float deg = juce::radiansToDegrees (std::atan2 (v.y, v.x)) + 90.0f;
        while (deg < -180.0f) deg += 360.0f;
        while (deg > 180.0f)  deg -= 360.0f;

        const auto& angles = LayoutData::instance().orderAngleDeg;
        float best = 1.0e9f;
        int bestIdx = index;
        for (int i = 0; i < 5; ++i)
        {
            const float delta = std::abs (shortestDelta (angles[i], deg));
            if (delta < best)
            {
                best = delta;
                bestIdx = i;
            }
        }
        gestureOpen = true;
        attachment.beginGesture();
        setApvtsIndex (bestIdx, false);
        dragStartPos = positionOfIndex (bestIdx);
        return;
    }

    gestureOpen = true;
    attachment.beginGesture();
}

void OrderRotarySwitch::mouseDrag (const juce::MouseEvent& e)
{
    const float dy = (float) (e.getMouseDownY() - e.y);
    if (std::abs (dy) > 3.0f)
        dragged = true;
    if (! dragged)
        return;

    const int steps = juce::roundToInt (dy / (26.0f * juce::jmax (0.6f, designScale)));
    const int candidate = clampPosition (dragStartPos + steps);   // up = clockwise
    if (candidate != position)
        setPosition (candidate, false);
}

void OrderRotarySwitch::mouseUp (const juce::MouseEvent&)
{
    if (! gestureOpen)
        return;

    if (! dragged && mouseDownInCentre)
        setPosition (clampPosition (position + 1), false);   // centre click steps clockwise

    attachment.endGesture();
    apvts.copyState();
    gestureOpen = false;
    dragged = false;
    mouseDownInCentre = false;
}

void OrderRotarySwitch::mouseWheelMove (const juce::MouseEvent&,
                                        const juce::MouseWheelDetails& wheel)
{
    if (wheel.deltaY == 0.0f)
        return;
    attachment.beginGesture();
    setPosition (clampPosition (position + (wheel.deltaY > 0.0f ? 1 : -1)), false);
    attachment.endGesture();
    apvts.copyState();
}
} // namespace gk
