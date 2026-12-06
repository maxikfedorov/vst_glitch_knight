#include "toggle_switch_3way.h"
#include "midi_cc_router.h"
#include "ui_theme.h"

#include <cmath>

namespace gk
{
namespace
{
// The design canvas of every switch sprite is 256 x 256, calibrated so that
// the hinge sits exactly on (128,128).  At 100 % UI scale the component is
// 70.39 px tall, which is the reference used for all shadow offsets below.
constexpr float kCanvas = 256.0f;
constexpr float kHinge = kCanvas * 0.5f;
constexpr float kDesignSide = 70.39f;
constexpr float kPxInSprite = kCanvas / kDesignSide;   // design px -> sprite px
constexpr float kMaxTravel = 1.08f;

float smoothstep (float edge0, float edge1, float x) noexcept
{
    if (edge0 == edge1)
        return x < edge0 ? 0.0f : 1.0f;
    const float t = juce::jlimit (0.0f, 1.0f, (x - edge0) / (edge1 - edge0));
    return t * t * (3.0f - 2.0f * t);
}
} // namespace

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
                      const float t = targetForIndex (index);
                      if (! ready)
                      {
                          targetPos = t;
                          animPos = t;
                          animVel = 0.0f;
                      }
                      else if (std::abs (t - targetPos) > 1.0e-6f)
                      {
                          startSpring (t);
                      }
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
    animPos = targetPos = targetForIndex (index);
    animVel = 0.0f;
    ready = true;
}

void ToggleSwitch3Way::setAnimationProgressForSnapshot (float pos)
{
    stopTimer();
    animPos = juce::jlimit (-kMaxTravel, kMaxTravel, pos);
    animVel = 0.0f;
    repaint();
}

void ToggleSwitch3Way::snapAnimationToTarget()
{
    stopTimer();
    targetPos = targetForIndex (index);
    animPos = targetPos;
    animVel = 0.0f;
    repaint();
}

void ToggleSwitch3Way::ensureTimer()
{
    if (isTimerRunning())
        return;

    if (juce::MessageManager::getInstance()->isThisTheMessageThread())
    {
        startTimerHz (60);
    }
    else
    {
        juce::Component::SafePointer<ToggleSwitch3Way> safe (this);
        juce::MessageManager::callAsync ([safe]
        {
            if (safe != nullptr)
                safe->startTimerHz (60);
        });
    }
}

void ToggleSwitch3Way::startSpring (float target)
{
    targetPos = target;
    const float distance = std::abs (targetPos - animPos);
    if (distance > 1.5f)
    {
        // Full throw CONSTANT <-> STRIKE: deeper swing with a clear pass
        // through CENTER (~150 ms).
        springOmega = 95.0f;
        springZeta = 0.55f;
    }
    else
    {
        // Neighbouring detent: quick ~110 ms snap with ~6 % overshoot.
        springOmega = 110.0f;
        springZeta = 0.56f;
    }
    ensureTimer();
}

void ToggleSwitch3Way::timerCallback()
{
    updateSpring (1.0f / 60.0f);
}

void ToggleSwitch3Way::updateSpring (float dt)
{
    constexpr int steps = 4;
    const float h = dt / (float) steps;

    for (int i = 0; i < steps; ++i)
    {
        const float accel = springOmega * springOmega * (targetPos - animPos)
                            - 2.0f * springZeta * springOmega * animVel;
        animVel += accel * h;
        animPos += animVel * h;
        animPos = juce::jlimit (-kMaxTravel, kMaxTravel, animPos);
    }

    if (std::abs (animPos - targetPos) < 0.002f && std::abs (animVel) < 0.01f)
    {
        animPos = targetPos;
        animVel = 0.0f;
        stopTimer();
    }

    repaint();
}

bool ToggleSwitch3Way::hitTest (int x, int y)
{
    juce::ignoreUnused (x, y);
    return true;   // includes the extended caption strip on the right
}

void ToggleSwitch3Way::paint (juce::Graphics& g)
{
    const float side = (float) getHeight();
    if (side <= 1.0f)
        return;

    const float psf = juce::jmax (1.0f,
                                  g.getInternalContext().getPhysicalPixelScaleFactor());
    g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);

    // ---- sprite-space canvas: 256 x 256, hinge at (128,128) -------------
    juce::Graphics::ScopedSaveState canvasState (g);
    g.addTransform (juce::AffineTransform::scale (side / kCanvas));

    auto base = mips.get ("sw_base.png", kCanvas, psf, 2.0f);
    if (! base.isValid())
        base = mips.getSource ("sw_base.png");   // synchronous first-frame fallback
    jassert (base.isValid());

    // Layer 0: static nut shadow on the pedal body.
    {
        juce::Graphics::ScopedSaveState layer (g);
        const float r = 80.0f;
        g.setColour (juce::Colours::black.withAlpha (0.24f));
        g.fillEllipse (kHinge + 2.5f * kPxInSprite - r,
                       kHinge + 3.5f * kPxInSprite - r, 2.0f * r, 2.0f * r);
    }

    // Layer 1: metal base (nut, washer, threaded well).
    if (base.isValid())
    {
        juce::Graphics::ScopedSaveState layer (g);
        // Critical: drawImage is multiplied by the current brush alpha.
        g.setColour (juce::Colours::white);
        g.setOpacity (1.0f);
        g.drawImage (base, juce::Rectangle<float> (0.0f, 0.0f, kCanvas, kCanvas));
    }

    if (! hideLever)
    {
        // ---- Layer 2: live dropping shadow, above the base, under the lever
        {
            juce::Graphics::ScopedSaveState layer (g);
            g.setColour (juce::Colours::white);
            g.setOpacity (1.0f);

            float dx = 9.0f, dy = 10.0f, rx = 8.0f, ry = 5.0f, alpha = 0.38f;
            if (animPos <= 0.0f)
            {
                const float u = juce::jlimit (0.0f, 1.0f, -animPos);
                dx = juce::jmap (u, 9.0f, 5.0f);
                dy = juce::jmap (u, 10.0f, -4.0f);
                rx = juce::jmap (u, 8.0f, 6.0f);
                ry = juce::jmap (u, 5.0f, 3.5f);
                alpha = juce::jmap (u, 0.38f, 0.30f);
            }
            else
            {
                const float d = juce::jlimit (0.0f, 1.0f, animPos);
                dx = juce::jmap (d, 9.0f, 6.0f);
                dy = juce::jmap (d, 10.0f, 14.0f);
                rx = juce::jmap (d, 8.0f, 9.0f);
                ry = juce::jmap (d, 5.0f, 6.5f);
                alpha = juce::jmap (d, 0.38f, 0.42f);
            }

            const float cx = kHinge + dx * kPxInSprite;
            const float cy = kHinge + dy * kPxInSprite;
            for (int i = 3; i >= 0; --i)
            {
                const float grow = 1.0f + 0.17f * (float) i;
                // Cumulative source-over opacity stays <= 0.32.
                const float a = alpha * (i == 0 ? 0.45f : 0.12f);
                g.setColour (juce::Colours::black.withAlpha (a));
                g.fillEllipse (cx - rx * grow * kPxInSprite,
                               cy - ry * grow * kPxInSprite,
                               2.0f * rx * grow * kPxInSprite,
                               2.0f * ry * grow * kPxInSprite);
            }
            // Mandatory: never leak the shadow colour into the metal sprites.
            g.setColour (juce::Colours::white);
            g.setOpacity (1.0f);
        }

        // ---- Layer 3: kinematic lever ---------------------------------
        {
            juce::Graphics::ScopedSaveState layer (g);
            g.setColour (juce::Colours::white);
            g.setOpacity (1.0f);

            auto drawLever = [&] (const juce::String& asset, float scaleX,
                                  float scaleY, float angle, float opacity,
                                  float shiftY)
            {
                if (opacity <= 0.002f)
                    return;
                auto sprite = mips.get (asset, kCanvas, psf, 2.0f);
                if (! sprite.isValid())
                    sprite = mips.getSource (asset);
                jassert (sprite.isValid());
                if (! sprite.isValid())
                    return;
                // Always reset the brush before drawing sprite pixels.
                g.setColour (juce::Colours::white);
                const auto transform = juce::AffineTransform::scale (scaleX, scaleY,
                                                                     kHinge, kHinge)
                                           .rotated (angle, kHinge, kHinge)
                                           .translated (0.0f, shiftY);
                g.setOpacity (juce::jlimit (0.0f, 1.0f, opacity));
                g.drawImageTransformed (sprite, transform, false);
                g.setOpacity (1.0f);
            };

        const float centreShift = animPos * 3.0f * kPxInSprite;
        if (animPos <= 0.0f)
        {
            const float u = juce::jlimit (0.0f, kMaxTravel, -animPos);
            const float scaleY = 0.44f + 0.56f * juce::jmin (u, 1.0f);
            const float scaleX = 1.0f + 0.05f * (1.0f - juce::jmin (u, 1.0f));
            const float angle = 0.014f * (1.0f - juce::jmin (u, 1.0f));
            const float wc = smoothstep (0.34f, 0.0f, u);
            drawLever ("sw_lever_up.png", scaleX, scaleY, angle,
                       1.0f - wc * 0.85f, 0.0f);
            drawLever ("sw_lever_center.png", 1.0f, 1.0f, 0.0f, wc,
                       centreShift);
        }
        else
        {
            const float d = juce::jlimit (0.0f, kMaxTravel, animPos);
            const float scaleY = 0.44f + 0.56f * juce::jmin (d, 1.0f);
            const float scaleX = 1.0f + 0.05f * (1.0f - juce::jmin (d, 1.0f));
            const float angle = -0.014f * (1.0f - juce::jmin (d, 1.0f));
            const float wc = smoothstep (0.34f, 0.0f, d);
            drawLever ("sw_lever_down.png", scaleX, scaleY, angle,
                       1.0f - wc * 0.85f, 0.0f);
            drawLever ("sw_lever_center.png", 1.0f, 1.0f, 0.0f, wc,
                       centreShift);
        }

        // ---- Sliding chrome glint on fast motion ----------------------
        if (std::abs (animVel) > 0.08f)
        {
            const float strength = juce::jlimit (0.0f, 1.0f,
                                                 (std::abs (animVel) - 0.08f) / 0.9f);
            const float dir = animPos <= 0.0f ? -1.0f : 1.0f;
            const float tip = 128.0f + dir * (116.0f
                                             * (0.44f + 0.56f
                                                * juce::jmin (std::abs (animPos), 1.0f)));
            g.setColour (juce::Colours::white.withAlpha (0.12f * strength));
            g.drawLine (kHinge, kHinge + dir * 22.0f * kPxInSprite,
                        kHinge, tip, 2.0f);
            g.setColour (juce::Colours::white);
        }
        }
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
    const float localY = e.position.y;

    const bool inLever = e.position.x < side * 0.98f;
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
