#include "order_rotary_switch.h"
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

bool nearestIndexOfAngle (float clickAngle, int& out)
{
    const auto& angles = LayoutData::instance().orderAngleDeg;
    float best = 1.0e9f;
    int bestIdx = -1;
    for (int i = 0; i < 5; ++i)
    {
        const float delta = std::abs (shortestDelta (angles[i], clickAngle));
        if (delta < best)
        {
            best = delta;
            bestIdx = i;
        }
    }
    out = bestIdx;
    return bestIdx >= 0;
}
} // namespace

OrderRotarySwitch::OrderRotarySwitch (juce::AudioProcessorValueTreeState& state,
                                      const ControlSpec& spec,
                                      SpriteMipCache& cache)
    : apvts (state),
      mips (cache),
      control (spec),
      attachment (*state.getParameter (spec.id),
                  [this] (float v)
                  {
                      const int newIndex = juce::jlimit (0, 4, juce::roundToInt (v * 4.0f));
                      if (newIndex != index)
                      {
                          index = newIndex;
                          startAnimation (LayoutData::instance().orderAngleDeg[index]);
                      }
                      repaint();
                  })
{
    param = apvts.getParameter (control.id);
    setTooltip ("ORDER: I. SCREAM / II. CYBER / III. SHARD / IV. FORGE / V. VEIL");
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
    currentAngle = targetAngle =
        LayoutData::instance().orderAngleDeg[juce::jlimit (0, 4, index)];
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
    const float r = (float) getWidth() * 0.25f * 1.15f;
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
    auto sprite = mips.get (control.sprite, spriteSize * 1.35f, psf);
    if (sprite.isValid())
    {
        const float w = (float) sprite.getWidth();
        const float h = (float) sprite.getHeight();
        const float k = spriteSize / w;
        const auto transform = juce::AffineTransform::translation (-w * 0.5f, -h * 0.5f)
                                   .scaled (k, k)
                                   .translated (centre.x, centre.y)
                                   .rotated (juce::degreesToRadians (-currentAngle),
                                             centre.x, centre.y);
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImageTransformed (sprite, transform, false);
    }
}

void OrderRotarySwitch::setIndex (int newIndex, bool completeGesture)
{
    newIndex = juce::jlimit (0, 4, newIndex);
    const float normalised = (float) newIndex / 4.0f;
    if (completeGesture)
        attachment.setValueAsCompleteGesture (normalised);
    else
        attachment.setValueAsPartOfGesture (normalised);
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
    currentAngle = animStartAngle + shortestDelta (animStartAngle, targetAngle) * eased;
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
    dragging = true;
    dragStartIndex = index;

    // Click inside the sector ring selects the nearest baked numeral.
    const auto centre = getLocalBounds().toFloat().getCentre();
    const auto v = e.position - centre;
    const float dist = v.getDistanceFromOrigin();
    const float visualR = (float) getWidth() * 0.25f;

    if (dist > visualR * 0.45f && dist < visualR * 2.4f)
    {
        float deg = juce::radiansToDegrees (std::atan2 (v.y, v.x)) + 90.0f;
        while (deg < -180.0f) deg += 360.0f;
        while (deg > 180.0f)  deg -= 360.0f;
        int clicked = 0;
        if (nearestIndexOfAngle (deg, clicked))
        {
            attachment.beginGesture();
            setIndex (clicked, false);
            attachment.endGesture();
            dragStartIndex = clicked;
            return;
        }
    }

    attachment.beginGesture();
}

void OrderRotarySwitch::mouseDrag (const juce::MouseEvent& e)
{
    const float dy = (float) (e.getMouseDownY() - e.y);
    const int step = (int) std::floor (std::abs (dy) / (26.0f * juce::jmax (0.6f, designScale)));
    if (step > 0)
    {
        const int candidate = juce::jlimit (0, 4, dragStartIndex + (dy > 0.0f ? step : -step));
        if (candidate != index)
            setIndex (candidate, false);
    }
}

void OrderRotarySwitch::mouseUp (const juce::MouseEvent&)
{
    if (dragging)
    {
        dragging = false;
        attachment.endGesture();
    }
}

void OrderRotarySwitch::mouseWheelMove (const juce::MouseEvent&,
                                        const juce::MouseWheelDetails& wheel)
{
    attachment.beginGesture();
    setIndex (index + (wheel.deltaY > 0.0f ? 1 : -1), false);
    attachment.endGesture();
}
} // namespace gk
