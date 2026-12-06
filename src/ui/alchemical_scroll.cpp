#include "alchemical_scroll.h"
#include "plugin_processor.h"
#include "midi_cc_router.h"
#include "ui_theme.h"
#include <cmath>

namespace gk
{
namespace
{
const juce::Colour kInk       { 0xffb8a684 };
const juce::Colour kGold      { 0xffe5be67 };
const juce::Colour kBright    { 0xfff0c76e };
const juce::Colour kCinnabar  { 0xffc84333 };
const juce::Colour kAmber     { 0xfff2b544 };
const juce::Colour kGrid      { 0xff292218 };

float noteHz (int note)
{
    return 440.0f * std::pow (2.0f, (float) (note - 69) / 12.0f);
}

juce::String noteName (int note)
{
    return juce::MidiMessage::getMidiNoteName (juce::jlimit (0, 127, note), true, true, 3);
}

void dashLine (juce::Graphics& g, float x0, float y0, float x1, float y1, float dash)
{
    juce::Path p;
    p.startNewSubPath (x0, y0);
    p.lineTo (x1, y1);
    juce::PathStrokeType stroke (0.9f);
    juce::Path dashed;
    float len = std::hypot (x1 - x0, y1 - y0);
    if (len <= 0.01f) return;
    for (float d = 0.0f; d < len; d += dash * 2.0f)
    {
        const float a = d / len, b = juce::jmin (1.0f, (d + dash) / len);
        dashed.startNewSubPath (x0 + (x1 - x0) * a, y0 + (y1 - y0) * a);
        dashed.lineTo (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b);
    }
    g.strokePath (dashed, stroke);
}
} // namespace

AlchemicalScroll::AlchemicalScroll (GlitchKnightProcessor& p, const juce::String& t,
                                    const juce::String& c, int tabIndex)
    : processor (p), title (t), caption (c), tab (tabIndex)
{
    startTimerHz (30);
}

void AlchemicalScroll::timerCallback()
{
    if (! isShowing())
        return;
    const int rev = processor.getMidiCcRouter().getRevision();
    if (rev != lastRevision)
    {
        lastRevision = rev;
        repaint();
    }
    // Brain envelope and meters change every block; a gentle 30 Hz repaint
    // keeps the scroll breathing without touching the audio thread.
    repaint();
}

juce::String AlchemicalScroll::orderTitle (int order) const
{
    static const char* const names[] = { "SCREAM", "CYBER", "SHARD", "FORGE", "VEIL" };
    return names[juce::jlimit (0, 4, order)];
}

void AlchemicalScroll::paint (juce::Graphics& g)
{
    const float s = scale;
    juce::Graphics::ScopedSaveState state (g);
    g.addTransform (juce::AffineTransform::scale (s));

    drawFrame (g, { 0.5f, 0.5f, (float) baseWidth - 1.0f, (float) baseHeight - 1.0f });
    drawGrid (g);

    switch (tab)
    {
        case 0: drawVoxPrima (g); break;
        case 1: drawFilumTemporis (g); break;
        case 2: drawSigillum (g); break;
        case 3: drawClypeus (g); break;
        default: drawRosa (g); break;
    }
}

void AlchemicalScroll::drawFrame (juce::Graphics& g, juce::Rectangle<float> r)
{
    g.setColour (juce::Colour (0xff15120e));
    g.fillRoundedRectangle (r, 6.0f);
    g.setColour (kGold.withAlpha (0.55f));
    g.drawRoundedRectangle (r, 6.0f, 1.1f);
    g.setColour (kGold.withAlpha (0.22f));
    g.drawRoundedRectangle (r.reduced (4.5f), 4.0f, 0.6f);

    // Heraldic corners, kept well away from the header text (>= 12 px).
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
    g.setFont (theme::uiFont (11.0f));
    g.setColour (juce::Colour (0xffcbb996));
    g.drawFittedText (caption, 30, 30, baseWidth - 58, 12,
                      juce::Justification::centredLeft, 1, 0.86f);
}

void AlchemicalScroll::drawGrid (juce::Graphics& g)
{
    g.setColour (kGrid.withAlpha (0.55f));
    for (float x = 14.0f; x < baseWidth - 12.0f; x += 18.0f)
        g.drawLine (x, 46.0f, x, baseHeight - 12.0f, 0.45f);
    for (float y = 58.0f; y < baseHeight - 12.0f; y += 18.0f)
        g.drawLine (14.0f, y, baseWidth - 14.0f, y, 0.45f);
}

void AlchemicalScroll::drawVoxPrima (juce::Graphics& g)
{
    const float strike = juce::jlimit (0.0f, 1.0f, processor.getEngine().getBrainStrike());
    const float tail = juce::jlimit (0.0f, 1.0f, processor.getEngine().getBrainTail());
    const float env = juce::jlimit (0.0f, 1.0f, processor.getEngine().getBrainEnv());
    const float baseY = 182.0f, gateY = 226.0f, left = 14.0f, right = baseWidth - 14.0f;

    juce::Path wave, fill;
    bool first = true;
    for (int i = 0; i <= 180; ++i)
    {
        const float t = (float) i / 180.0f;
        const float pick = std::exp (-std::pow ((t - 0.075f) / 0.016f, 2.0f));
        const float carrier = std::sin (juce::MathConstants<float>::twoPi
                                        * (5.0f * t + 9.0f * t * t)) * std::exp (-t / 0.55f);
        const float e = pick + 0.28f * std::exp (-t / 0.38f) * carrier;
        const float x = left + t * (right - left);
        const float y = baseY - 62.0f * e;
        if (first) { wave.startNewSubPath (x, y); fill.startNewSubPath (x, gateY); fill.lineTo (x, y); first = false; }
        else { wave.lineTo (x, y); fill.lineTo (x, y); }
    }
    fill.lineTo (right, gateY);
    fill.closeSubPath();
    g.setColour (kGold.withAlpha (0.06f + 0.12f * tail + 0.06f * env));
    g.fillPath (fill);

    g.setColour (kGold.withAlpha (0.25f));
    g.strokePath (wave, juce::PathStrokeType (3.4f));
    g.setColour (kBright);
    g.strokePath (wave, juce::PathStrokeType (1.8f));

    // STRIKE burst
    const float sx = left + 0.075f * (right - left);
    const float sy = baseY - 62.0f;
    g.setColour (kAmber.withAlpha (0.55f + 0.45f * strike));
    for (int k = 0; k < 10; ++k)
    {
        const float a = (float) k * juce::MathConstants<float>::pi / 5.0f;
        const float rr = (k % 2 == 0 ? 11.0f : 6.0f) * (0.8f + 0.4f * strike);
        g.drawLine (sx, sy, sx + std::cos (a) * rr, sy + std::sin (a) * rr,
                    1.2f + 0.6f * strike);
    }
    g.setFont (theme::uiBoldFont (11.0f));
    g.setColour (kAmber);
    g.drawText ("STRIKE", (int) sx + 10, (int) sy - 20, 52, 12,
                juce::Justification::centredLeft, false);
    g.setColour (kGold.withAlpha (0.5f + 0.4f * tail));
    g.setFont (theme::uiFont (10.5f));
    g.drawText ("TAIL", (int) (left + 0.60f * (right - left)), (int) baseY - 18, 40, 12,
                juce::Justification::centredLeft, false);

    // Gate threshold and hatched silence
    g.setColour (juce::Colour (0xff8e8068).withAlpha (0.9f));
    dashLine (g, left, gateY, right, gateY, 4.0f);
    for (float x = left; x < right; x += 9.0f)
    {
        g.setColour (juce::Colour (0xff6e7478).withAlpha (0.18f));
        g.drawLine (x, gateY + 2.0f, x + 30.0f, baseHeight - 18.0f, 0.5f);
    }
    g.setFont (theme::uiFont (10.5f));
    g.setColour (kInk);
    g.drawText ("GATE -60 dBFS", (int) left + 2, (int) gateY + 4, 100, 12,
                juce::Justification::centredLeft, false);

    // BPF bracket
    auto fx = [left, right] (float f)
    {
        return left + (right - left) * std::log10 (f / 20.0f) / 3.0f;
    };
    const float xl = fx (150.0f), xh = fx (4000.0f), by = 68.0f;
    g.setColour (kGold.withAlpha (0.85f));
    juce::Path bracket;
    bracket.startNewSubPath (xl, by + 6.0f); bracket.lineTo (xl, by);
    bracket.lineTo (xh, by); bracket.lineTo (xh, by + 6.0f);
    g.strokePath (bracket, juce::PathStrokeType (0.9f));
    g.setFont (theme::uiFont (10.5f));
    g.setColour (kInk);
    g.drawText ("BPF 150 Hz", (int) xl, (int) by - 14, 80, 12,
                juce::Justification::centredLeft, false);
    g.drawText ("4 kHz", (int) xh - 34, (int) by - 14, 34, 12,
                juce::Justification::centredRight, false);
}

void AlchemicalScroll::drawFilumTemporis (juce::Graphics& g)
{
    const float y0 = 148.0f, left = 14.0f, right = baseWidth - 14.0f;
    const float cleave = (float) juce::jlimit (5.0f, 250.0f,
        (float) (processor.getApvts().getRawParameterValue ("CORE_CLEAVE")->load()));
    const float spacing = juce::jlimit (24.0f, 62.0f, 14.0f + cleave * 0.18f);
    const int shape = (int) processor.getApvts().getRawParameterValue ("ADV_DRIFT_SHAPE")->load();
    const float duck = processor.getApvts().getRawParameterValue ("ADV_THRU_DUCK")->load() / 100.0f;

    // Duck shadow
    for (int i = 0; i < 4; ++i)
    {
        g.setColour (juce::Colour (0xff0d0b09).withAlpha (0.05f + 0.04f * i + 0.12f * duck));
        g.fillRect (left, y0 + 24.0f + (float) i * 11.0f, right - left, 11.0f);
    }

    // Echo threads
    for (int k = 0; k < 3; ++k)
    {
        g.setColour (kGold.withAlpha (0.15f - 0.04f * (float) k));
        g.drawLine (left, y0 + 16.0f + 12.0f * (float) k,
                    right, y0 + 16.0f + 12.0f * (float) k, 1.0f);
    }

    juce::Path thread;
    for (int i = 0; i <= 200; ++i)
    {
        const float t = (float) i / 200.0f;
        const float x = left + t * (right - left);
        const float y = y0 + 2.2f * std::sin (x / 17.0f);
        if (i == 0) thread.startNewSubPath (x, y); else thread.lineTo (x, y);
    }
    g.setColour (kBright);
    g.strokePath (thread, juce::PathStrokeType (1.9f));

    for (float x = left + 6.0f; x < right - 6.0f; x += spacing)
    {
        g.setColour (kGold.withAlpha (0.85f));
        g.drawLine (x, y0 - 11.0f, x, y0 + 13.0f, 1.2f);
        g.setColour (kCinnabar);
        g.drawLine (x - 3.0f, y0 - 7.0f, x + 3.0f, y0 - 4.0f, 1.0f);
        g.drawLine (x - 3.0f, y0 + 9.0f, x + 3.0f, y0 + 12.0f, 1.0f);
        juce::Path arc;
        arc.addCentredArc (x, y0, 11.0f, 12.0f, 0.0f,
                           juce::degreesToRadians (-70.0f),
                           juce::degreesToRadians (70.0f), true);
        g.setColour (kAmber.withAlpha (0.8f));
        g.strokePath (arc, juce::PathStrokeType (0.9f));
    }

    // Drift curve per shape
    juce::Path drift;
    for (int i = 0; i <= 100; ++i)
    {
        const float t = (float) i / 100.0f;
        float y = y0 + 8.0f;
        if (shape == 0) y += 62.0f * std::pow (t, 1.7f);
        else if (shape == 1) y += 62.0f * (1.0f - std::pow (t, 1.7f));
        else if (shape == 2) y += 62.0f * (float) ((int) (t * 7.0f) % 2) * 0.7f + 8.0f * std::sin (t * 44.0f);
        else y += 62.0f * (1.0f - std::abs (2.0f * t - 1.0f));
        const float x = left + t * (right - left);
        if (i == 0) drift.startNewSubPath (x, y); else drift.lineTo (x, y);
    }
    g.setColour (kCinnabar.withAlpha (0.9f));
    g.strokePath (drift, juce::PathStrokeType (1.8f));

    g.setFont (theme::uiFont (10.5f));
    g.setColour (kInk);
    g.drawText ("CLEAVE " + juce::String (cleave, 0) + " ms   XFADE "
                    + juce::String (processor.getApvts().getRawParameterValue ("ADV_XFADE_MS")->load(), 1)
                    + " ms",
                16, 82, 220, 12, juce::Justification::centredLeft, false);
    static const char* const shapes[] = { "TAPE-STOP", "PITCH-UP", "RANDOM-CHOP", "REVERSE" };
    g.setColour (kCinnabar);
    g.setFont (theme::uiBoldFont (11.0f));
    g.drawText (shapes[juce::jlimit (0, 3, shape)], 16, 240, 150, 12,
                juce::Justification::centredLeft, false);
    g.setFont (theme::uiFont (10.5f));
    g.setColour (kInk);
    g.drawText ("THRU / DUCK " + juce::String (duck * 100.0f, 0) + " %",
                150, 240, 140, 12, juce::Justification::centredRight, false);
}

void AlchemicalScroll::drawOrderPills (juce::Graphics& g)
{
    const int order = juce::jlimit (0, 4, (int) processor.getApvts()
                                             .getRawParameterValue ("CORE_ORDER")->load());
    static const char* const roman[] = { "I", "II", "III", "IV", "V" };
    for (int i = 0; i < 5; ++i)
    {
        juce::Rectangle<float> pill (14.0f + (float) i * 56.0f, 54.0f, 48.0f, 20.0f);
        const bool on = i == order;
        g.setColour (on ? kBright.withAlpha (0.2f) : juce::Colour (0xff1a1611));
        g.fillRoundedRectangle (pill, 3.0f);
        g.setColour ((on ? kBright : kGold).withAlpha (on ? 0.9f : 0.35f));
        g.drawRoundedRectangle (pill, 3.0f, 0.8f);
        g.setFont (theme::displayFont (11.0f));
        g.setColour (on ? kBright : kInk);
        g.drawText (roman[i], pill, juce::Justification::centred, false);
    }
}

void AlchemicalScroll::drawSigil (juce::Graphics& g, int order,
                                  juce::Point<float> c, float r)
{
    g.setColour (kGold.withAlpha (0.22f));
    g.drawEllipse (juce::Rectangle<float> (r * 2.0f, r * 2.0f).withCentre (c), 0.7f);

    if (order == 0) // SCREAM
    {
        g.setColour (kBright);
        g.drawLine (c.x - r, c.y, c.x - 8.0f, c.y, 1.7f);
        for (int sign : { -1, 1 })
        {
            juce::Path bolt;
            for (int i = 0; i <= 10; ++i)
            {
                const float t = (float) i / 10.0f;
                const float x = c.x - 8.0f + t * (r + 8.0f);
                const float y = c.y + (float) sign * (18.0f * std::sin (t * juce::MathConstants<float>::pi))
                                + (i % 2 ? 6.0f : -6.0f);
                if (i == 0) bolt.startNewSubPath (x, c.y); else bolt.lineTo (x, y);
            }
            g.setColour (kCinnabar);
            g.strokePath (bolt, juce::PathStrokeType (1.6f));
        }
        g.setColour (kAmber.withAlpha (0.7f));
        for (int k = 0; k < 3; ++k)
            g.drawEllipse (juce::Rectangle<float> (24.0f + (float) k * 14.0f,
                                                   20.0f + (float) k * 12.0f)
                               .withCentre ({ c.x - 20.0f + (float) k * 26.0f, c.y - 22.0f }), 0.8f);
    }
    else if (order == 1) // CYBER
    {
        g.setColour (kGold);
        g.drawEllipse (juce::Rectangle<float> (r * 1.2f, r * 1.2f)
                           .withCentre ({ c.x - 16.0f, c.y }), 1.2f);
        g.drawEllipse (juce::Rectangle<float> (r * 0.9f, r * 1.2f)
                           .withCentre ({ c.x + 16.0f, c.y }), 1.2f);
        g.setColour (kCinnabar);
        for (int k = -2; k <= 2; ++k)
            g.drawLine (c.x - r, c.y + (float) k * 9.0f, c.x + r, c.y + (float) k * 9.0f,
                        0.7f);
        juce::Path stair;
        for (int i = 0; i < 8; ++i)
        {
            const float x = c.x - r + (float) i * (r * 0.25f);
            const float y = c.y + 28.0f - (float) (i % 4) * 6.0f;
            if (i == 0) stair.startNewSubPath (x, y); else stair.lineTo (x, y);
        }
        g.setColour (kAmber);
        g.strokePath (stair, juce::PathStrokeType (1.2f));
    }
    else if (order == 2) // SHARD
    {
        juce::Path shard;
        const int pts = 9;
        for (int i = 0; i < pts; ++i)
        {
            const float a = (float) i / (float) pts * juce::MathConstants<float>::twoPi;
            const float rr = r * (0.45f + 0.55f * (float) ((i * 37) % 11) / 10.0f);
            const auto p = c.getPointOnCircumference (rr, a);
            if (i == 0) shard.startNewSubPath (p); else shard.lineTo (p);
        }
        shard.closeSubPath();
        g.setColour (kCinnabar.withAlpha (0.18f));
        g.fillPath (shard);
        g.setColour (kGold);
        g.strokePath (shard, juce::PathStrokeType (1.2f));
        g.setColour (kGrid.brighter (0.25f));
        for (float x = c.x - r; x < c.x + r; x += 9.0f)
            g.drawLine (x, c.y - r, x, c.y + r, 0.4f);
    }
    else if (order == 3) // FORGE
    {
        juce::Path wave;
        for (int i = 0; i <= 100; ++i)
        {
            const float t = (float) i / 100.0f;
            const float x = c.x - r + t * r * 2.0f;
            const float y = c.y + 18.0f * std::sin (t * juce::MathConstants<float>::pi * 3.0f)
                                  * (1.0f - 0.35f * t);
            if (i == 0) wave.startNewSubPath (x, y); else wave.lineTo (x, y);
        }
        g.setColour (kBright);
        g.strokePath (wave, juce::PathStrokeType (1.8f));
        g.setColour (kAmber);
        for (int n = 0; n <= 4; ++n)
        {
            const float x = c.x - r + (float) n * r * 0.5f;
            g.fillEllipse (juce::Rectangle<float> (5.0f, 5.0f).withCentre ({ x, c.y }));
        }
        int note = processor.getEngine().getLastMidiNote();
        if (note < 0)
            note = 28 + (int) std::lround (processor.getApvts()
                         .getRawParameterValue ("CORE_DISCORD")->load() * 36.0f);
        g.setFont (theme::uiBoldFont (11.0f));
        g.setColour (kGold);
        g.drawText (noteName (note), (int) c.x - 20, (int) c.y + 28, 40, 12,
                    juce::Justification::centred, false);
    }
    else // VEIL
    {
        juce::Path ribbon;
        for (int i = 0; i <= 120; ++i)
        {
            const float t = (float) i / 120.0f;
            const float x = c.x - r + t * r * 2.0f;
            const float y = c.y + 14.0f * std::sin (t * juce::MathConstants<float>::pi * 4.0f);
            if (i == 0) ribbon.startNewSubPath (x, y); else ribbon.lineTo (x, y);
        }
        g.setColour (kGold.withAlpha (0.85f));
        g.strokePath (ribbon, juce::PathStrokeType (3.2f));
        g.setColour (juce::Colour (0xff15120e));
        for (int k = 0; k < 4; ++k)
            g.fillEllipse (juce::Rectangle<float> (10.0f, 18.0f)
                               .withCentre ({ c.x - r * 0.6f + (float) k * r * 0.4f,
                                              c.y + (float) ((k % 2) * 8 - 4) }));
    }
}

void AlchemicalScroll::drawSigillum (juce::Graphics& g)
{
    drawOrderPills (g);
    const int order = juce::jlimit (0, 4, (int) processor.getApvts()
                                             .getRawParameterValue ("CORE_ORDER")->load());
    drawSigil (g, order, { 152.0f, 178.0f }, 58.0f);

    g.setFont (theme::uiBoldFont (11.0f));
    g.setColour (kCinnabar);
    g.drawText ("ORDER " + juce::String (order + 1) + " - " + orderTitle (order),
                16, 258, baseWidth - 32, 12, juce::Justification::centred, false);
    g.setFont (theme::uiFont (10.5f));
    g.setColour (kInk);
    g.drawText ("CLICK A PILL TO CHANGE CORE_ORDER",
                16, 278, baseWidth - 32, 12, juce::Justification::centred, false);
}

void AlchemicalScroll::drawClypeus (juce::Graphics& g)
{
    const float left = 16.0f, right = baseWidth - 16.0f;
    const float top = 64.0f, bottom = 216.0f;
    auto fx = [left, right] (float f)
    {
        return left + (right - left) * std::log10 (f / 20.0f) / 3.0f;
    };

    // Hatching of the rejected zones (soft, translucent).
    const float xHpf = fx (30.0f), xLpf = fx (18000.0f);
    g.setColour (juce::Colour (0xff0d0b09).withAlpha (0.35f));
    g.fillRect (left, top, xHpf - left, bottom - top);
    g.fillRect (xLpf, top, right - xLpf, bottom - top);
    for (float x = left; x < xHpf; x += 7.0f)
    {
        g.setColour (kCinnabar.withAlpha (0.18f));
        g.drawLine (x, top, x + 32.0f, bottom, 0.6f);
    }
    for (float x = xLpf; x < right; x += 7.0f)
    {
        g.setColour (kInk.withAlpha (0.18f));
        g.drawLine (x, top, x + 32.0f, bottom, 0.6f);
    }

    // Response curve.
    juce::Path curve;
    for (int i = 0; i <= 240; ++i)
    {
        const float t = (float) i / 240.0f;
        const float f = 20.0f * std::pow (1000.0f, t);
        float db = 0.0f;
        if (f < 30.0f) db += 20.0f * std::log10 (f / 30.0f);
        if (f > 18000.0f) db += -12.0f * std::log10 (f / 18000.0f);
        db += 3.0f * std::exp (-std::pow (std::log10 (f / 2500.0f), 2.0f) / (2.0f * 0.035f * 0.035f));
        db = juce::jlimit (-26.0f, 8.0f, db);
        const float x = left + t * (right - left);
        const float y = bottom - (db + 26.0f) / 34.0f * (bottom - top);
        if (i == 0) curve.startNewSubPath (x, y); else curve.lineTo (x, y);
    }
    g.setColour (kBright);
    g.strokePath (curve, juce::PathStrokeType (2.0f));
    g.setColour (kGold.withAlpha (0.25f));
    g.strokePath (curve, juce::PathStrokeType (3.2f));

    // Pick transient: strictly upward from the curve, never through the axis.
    const float px = fx (2500.0f);
    const float py = bottom - (3.0f + 26.0f) / 34.0f * (bottom - top);
    g.setColour (kAmber);
    g.drawLine (px, py, px, py - 26.0f, 1.0f);
    g.fillEllipse (juce::Rectangle<float> (5.0f, 5.0f).withCentre ({ px, py - 26.0f }));
    g.setFont (theme::uiBoldFont (11.0f));
    g.drawText ("PICK 2.5 kHz", (int) px + 4, (int) py - 34, 92, 12,
                juce::Justification::centredLeft, false);

    // Axis and labels.
    g.setColour (kGold.withAlpha (0.55f));
    g.drawLine (left, bottom, right, bottom, 0.8f);
    g.setFont (theme::uiFont (10.5f));
    for (const auto& [f, label] : std::initializer_list<std::pair<float, const char*>> {
             { 20.0f, "20" }, { 100.0f, "100" }, { 1000.0f, "1k" },
             { 10000.0f, "10k" }, { 20000.0f, "20k" } })
    {
        const float x = fx (f);
        g.setColour (kGold.withAlpha (0.55f));
        g.drawLine (x, bottom, x, bottom + 4.0f, 0.7f);
        g.setColour (kInk);
        g.drawText (label, (int) x - 12, (int) bottom + 6, 24, 12,
                    juce::Justification::centred, false);
    }

    // Pre-sat inset, clear of the curve.
    juce::Rectangle<float> inset (baseWidth - 98.0f, 238.0f, 82.0f, 58.0f);
    g.setColour (juce::Colour (0xff19140f));
    g.fillRoundedRectangle (inset, 3.0f);
    g.setColour (kGold.withAlpha (0.4f));
    g.drawRoundedRectangle (inset, 3.0f, 0.6f);
    g.setFont (theme::uiBoldFont (11.0f));
    g.setColour (kInk);
    g.drawText ("PRE-SAT", (int) inset.getX() + 5, (int) inset.getY() + 4, 70, 12,
                juce::Justification::centredLeft, false);
    juce::Path sat;
    for (int i = 0; i <= 60; ++i)
    {
        const float u = -1.0f + 2.0f * (float) i / 60.0f;
        const float v = std::tanh (2.4f * u) / std::tanh (2.4f);
        const float x = inset.getX() + 6.0f + (u + 1.0f) * 0.5f * (inset.getWidth() - 12.0f);
        const float y = inset.getBottom() - 7.0f - (v + 1.0f) * 0.5f * (inset.getHeight() - 24.0f);
        if (i == 0) sat.startNewSubPath (x, y); else sat.lineTo (x, y);
    }
    g.setColour (kAmber);
    g.strokePath (sat, juce::PathStrokeType (1.0f));
}

void AlchemicalScroll::drawRosa (juce::Graphics& g)
{
    const bool reverse = processor.getApvts().getRawParameterValue ("ADV_SIGNAL_ORDER")->load() > 0.5f;
    const int spread = (int) processor.getApvts().getRawParameterValue ("ADV_STEREO_SPREAD")->load();

    g.setFont (theme::uiFont (10.5f));
    g.setColour (kInk);
    const auto pathText = reverse
        ? juce::String::fromUTF8 ("PATH B  \xc2\xb7  MUTATOR \xe2\x86\x92 TEMPORAL")
        : juce::String::fromUTF8 ("PATH A  \xc2\xb7  TEMPORAL \xe2\x86\x92 MUTATOR");
    g.drawFittedText (pathText, 20, 56, baseWidth - 40, 12,
                      juce::Justification::centred, 1, 0.8f);

    auto chamber = [&g] (juce::Rectangle<float> r, const juce::String& label)
    {
        g.setColour (juce::Colour (0xff17130e));
        g.fillRoundedRectangle (r, 4.0f);
        g.setColour (kGold.withAlpha (0.8f));
        g.drawRoundedRectangle (r, 4.0f, 1.0f);
        g.setColour (kGold.withAlpha (0.28f));
        g.drawRoundedRectangle (r.reduced (3.0f), 3.0f, 0.6f);
        g.setFont (theme::displayFont (11.0f));
        g.setColour (kGold);
        g.drawText (label, r, juce::Justification::centred, false);
    };
    chamber ({ 12.0f, 74.0f, 106.0f, 66.0f }, "TEMPORAL");
    chamber ({ 186.0f, 74.0f, 106.0f, 66.0f }, "MUTATOR");

    // Large clean arrow between the chambers, no clipped text.
    juce::Path arrow;
    const float ay = 107.0f;
    arrow.startNewSubPath (reverse ? 178.0f : 126.0f, ay);
    arrow.lineTo (reverse ? 126.0f : 178.0f, ay);
    g.setColour (kBright);
    g.strokePath (arrow, juce::PathStrokeType (2.2f));
    const float tipX = reverse ? 126.0f : 178.0f;
    juce::Path head;
    const float dir = reverse ? -1.0f : 1.0f;
    head.startNewSubPath (tipX - dir * 7.0f, ay - 6.0f);
    head.lineTo (tipX, ay);
    head.lineTo (tipX - dir * 7.0f, ay + 6.0f);
    g.strokePath (head, juce::PathStrokeType (2.2f));

    // Compass: vertical needle at 0 %, ghost diamond for the full range.
    const juce::Point<float> c { baseWidth * 0.5f, 198.0f };
    const float r = 36.0f;
    g.setColour (kGold.withAlpha (0.65f));
    g.drawEllipse (juce::Rectangle<float> (r * 2.0f, r * 2.0f).withCentre (c), 0.9f);
    g.setColour (kGold.withAlpha (0.25f));
    g.drawEllipse (juce::Rectangle<float> (r * 1.7f, r * 1.7f).withCentre (c), 0.6f);
    for (int k = 0; k < 8; ++k)
    {
        const float a = (float) k * juce::MathConstants<float>::pi / 4.0f;
        g.setColour (kGold.withAlpha (0.5f));
        const auto p0 = c.getPointOnCircumference (r - 8.0f, a);
        const auto p1 = c.getPointOnCircumference (r, a);
        g.drawLine (p0.x, p0.y, p1.x, p1.y, 0.7f);
    }
    juce::Path diamond;
    const float halfW = 3.0f + 0.30f * (float) spread;
    diamond.startNewSubPath (c.x, c.y - r + 4.0f);
    diamond.lineTo (c.x + halfW, c.y);
    diamond.lineTo (c.x, c.y + r - 4.0f);
    diamond.lineTo (c.x - halfW, c.y);
    diamond.closeSubPath();
    g.setColour (kAmber.withAlpha (0.55f));
    g.strokePath (diamond, juce::PathStrokeType (0.9f));
    g.setColour (kBright);
    g.drawLine (c.x, c.y - r + 8.0f, c.x, c.y + r - 8.0f, 1.5f);

    g.setFont (theme::uiBoldFont (11.0f));
    g.setColour (kInk);
    g.drawText ("M/S COMPASS  -  SPREAD " + juce::String (spread) + " %",
                20, 240, baseWidth - 40, 12, juce::Justification::centred, false);

    // Note tape C1..C7.
    const float ty = 280.0f, xa = 18.0f, xb = baseWidth - 18.0f;
    g.setColour (kGold.withAlpha (0.55f));
    g.drawLine (xa, ty, xb, ty, 0.9f);
    g.setColour (kAmber.withAlpha (0.28f));
    g.fillRect (juce::Rectangle<float> (xa + (xb - xa) * 24.0f / 127.0f, ty - 4.0f,
                                         (xb - xa) * (96.0f - 24.0f) / 127.0f, 8.0f));
    g.setFont (theme::uiFont (10.5f));
    for (const auto& [n, label] : std::initializer_list<std::pair<int, const char*>> {
             { 24, "C1" }, { 36, "C2" }, { 48, "C3" }, { 60, "C4" },
             { 72, "C5" }, { 84, "C6" }, { 96, "C7" } })
    {
        const float x = xa + (xb - xa) * (float) n / 127.0f;
        g.setColour (kGold.withAlpha (0.75f));
        g.drawLine (x, ty - 5.0f, x, ty + 5.0f, 0.7f);
        g.setColour (kInk);
        g.drawText (label, (int) x - 10, (int) ty + 8, 20, 12,
                    juce::Justification::centred, false);
    }
}

void AlchemicalScroll::mouseDown (const juce::MouseEvent& e)
{
    if (tab != 2)
        return;
    const auto p = e.position / juce::jmax (0.01f, scale);
    if (p.y < 52.0f || p.y > 76.0f)
        return;
    for (int i = 0; i < 5; ++i)
    {
        juce::Rectangle<float> pill (14.0f + (float) i * 56.0f, 54.0f, 48.0f, 20.0f);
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
            repaint();
            return;
        }
    }
}
} // namespace gk
