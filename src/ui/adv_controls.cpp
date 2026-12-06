#include "adv_controls.h"
#include "midi_cc_router.h"
#include "ui_theme.h"
#include <cmath>

namespace gk
{
namespace
{
juce::String noteName (int note)
{
    return juce::MidiMessage::getMidiNoteName (juce::jlimit (0, 127, note), true, true, 3);
}

void drawCard (juce::Graphics& g, juce::Rectangle<float> r, float s)
{
    g.setColour (juce::Colour (0xff1a1611));
    g.fillRoundedRectangle (r, 6.0f * s);
    g.setColour (theme::barOutline().withAlpha (0.42f));
    g.drawRoundedRectangle (r.reduced (0.5f * s), 6.0f * s, 0.7f * s);
}

void drawLearnFrame (juce::Graphics& g, juce::Rectangle<float> r, bool learning,
                     bool mapped, float s)
{
    if (learning)
    {
        const float pulse = 0.55f + 0.45f * (float) (0.5 + 0.5 * std::sin (
            juce::Time::getMillisecondCounterHiRes() * 0.012));
        g.setColour (theme::activeText().withAlpha (pulse));
        g.drawRoundedRectangle (r.reduced (0.8f * s), 6.0f * s, 1.4f * s);
        g.setFont (theme::boldFont (juce::jmax (10.0f, 10.0f * s)));
        g.drawText ("LEARN", r.reduced (4.0f * s).removeFromTop (12.0f * s),
                    juce::Justification::centredRight, false);
    }
    else if (mapped)
    {
        g.setColour (theme::cinnabar());
        g.fillEllipse (juce::Rectangle<float> (4.0f * s, 4.0f * s)
                           .withCentre ({ r.getRight() - 7.0f * s, 7.0f * s }));
    }
}

juce::String valueTextFor (const AdvControlSpec& c, float v)
{
    const auto id = c.id;
    if (id == "ADV_MIDI_NOTE_MIN" || id == "ADV_MIDI_NOTE_MAX")
        return noteName ((int) std::lround (v));
    if (id == "ADV_BRAIN_BPF_HI")
        return juce::String (v / 1000.0f, 1) + " kHz";
    if (id == "ADV_LPF_MANUAL" || id == "ADV_MID_FREQ")
        return juce::String (v / 1000.0f, 2) + " kHz";
    if (c.unit == "dBFS") return juce::String (v, 0) + " dBFS";
    if (c.unit == "dB")
        return (v > 0.0f ? "+" : "") + juce::String (v, 1) + " dB";
    if (c.unit == "%") return juce::String (v, 0) + " %";
    if (c.unit == "ms") return juce::String (v, v < 10.0f ? 1 : 0) + " ms";
    if (c.unit == "Hz") return juce::String (v, 0) + " Hz";
    if (c.unit == "c") return (v > 0.0f ? "+" : "") + juce::String (v, 0) + " c";
    if (c.unit == "st") return juce::String (v, 0) + " st";
    if (c.unit == "bit") return juce::String (v, 0) + " bit";
    if (id == "ADV_SR_REDUCE") return juce::String (v, 0) + juce::String::fromUTF8 ("\xc3\x97");
    return juce::String (v, c.decimals);
}
} // namespace

//==============================================================================
AdvMiniKnob::AdvMiniKnob (juce::AudioProcessorValueTreeState& state,
                          MidiCcRouter& r, const AdvControlSpec& s, int order)
    : apvts (state), router (r), spec (s), activeOrder (order),
      attachment (*state.getParameter (s.id),
                  [this] (float v)
                  {
                      value = v;
                      norm = param != nullptr ? param->convertTo0to1 (v) : 0.0f;
                      repaint();
                  },
                  state.undoManager)
{
    param = state.getParameter (spec.id);
    paramIndex = router.getParamIndexForId (spec.id);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
}

bool AdvMiniKnob::isDimmed() const
{
    if (spec.isLinked)
    {
        if (auto* link = apvts.getRawParameterValue ("ADV_PURGE_LINK"))
            return link->load() > 0.5f;
    }
    if (spec.hasDim)
    {
        if (auto* dim = apvts.getRawParameterValue (spec.dimParam))
            return spec.dimEquals ? (dim->load() > 0.5f) : (dim->load() <= 0.5f);
    }
    return false;
}

bool AdvMiniKnob::isRelevant() const
{
    static const char* const relevant[5][5] = {
        { "ADV_PITCH_MIX", "ADV_PITCH_MICRO", "ADV_COMB_DELAY", "ADV_COMB_FEEDBACK", nullptr },
        { "ADV_RING_FS_MORPH", "ADV_BIT_DEPTH", "ADV_SR_REDUCE", "ADV_CRUSH_MIX", nullptr },
        { "ADV_COMB_DELAY", "ADV_COMB_FEEDBACK", "ADV_BIT_DEPTH", "ADV_CRUSH_MIX", nullptr },
        { "ADV_COMB_DELAY", "ADV_COMB_FEEDBACK", "ADV_MIDI_PITCH_FOLLOW", "ADV_PITCH_MICRO", nullptr },
        { "ADV_PITCH_MICRO", "ADV_PITCH_SMOOTH", "ADV_CRUSH_MIX", nullptr, nullptr }
    };
    const int o = juce::jlimit (0, 4, activeOrder);
    for (const auto* id : relevant[o])
        if (id != nullptr && spec.id == id)
            return true;
    return false;
}

juce::String AdvMiniKnob::linkedText() const
{
    float purge = 0.0f;
    if (auto* p = apvts.getRawParameterValue ("CORE_PURGE"))
        purge = p->load();
    if (spec.id == "ADV_HPF_MANUAL")
        return juce::String (30.0f + purge * 250.0f, 0) + " Hz";
    if (spec.id == "ADV_LPF_MANUAL")
        return juce::String ((18.0f - purge * 12.8f), 1) + " kHz";
    if (spec.id == "ADV_MID_GAIN")
        return "+" + juce::String (purge * 4.5f, 1) + " dB";
    return valueTextFor (spec, value);
}

juce::String AdvMiniKnob::valueText() const
{
    if (isDimmed() && spec.isLinked)
        return linkedText();
    return valueTextFor (spec, value);
}

void AdvMiniKnob::paint (juce::Graphics& g)
{
    auto r = getLocalBounds().toFloat();
    const float s = scale;
    const bool dim = isDimmed();
    const bool gateOff = dim && ! spec.isLinked;
    drawCard (g, r, s);

    const float cx = r.getWidth() * 0.5f;
    const float cy = 30.0f * s;
    const float rad = 16.0f * s;
    const auto centre = juce::Point<float> (cx, cy);

    g.setColour (juce::Colour (0xff120f0b));
    g.fillEllipse (juce::Rectangle<float> (rad * 2.15f, rad * 2.15f).withCentre (centre));
    g.setColour (gateOff ? juce::Colour (0xff1b1813)
                         : (dim ? juce::Colour (0xff2f2920) : juce::Colour (0xff26201a)));
    g.fillEllipse (juce::Rectangle<float> (rad * 2.0f, rad * 2.0f).withCentre (centre));
    g.setColour (theme::gold().withAlpha (gateOff ? 0.28f : (dim ? 0.55f : 0.75f)));
    g.drawEllipse (juce::Rectangle<float> (rad * 2.0f, rad * 2.0f).withCentre (centre),
                   1.0f * s);

    const float start = juce::degreesToRadians (-135.0f);
    const float end = juce::degreesToRadians (135.0f);
    const float angle = start + norm * (end - start);

    juce::Path track;
    track.addCentredArc (cx, cy, rad - 2.0f * s, rad - 2.0f * s, 0.0f, start, end, true);
    g.setColour (gateOff ? juce::Colour (0xff2b251b) : juce::Colour (0xff3a3020));
    g.strokePath (track, juce::PathStrokeType (1.8f * s));

    juce::Path val;
    val.addCentredArc (cx, cy, rad - 2.0f * s, rad - 2.0f * s, 0.0f, start, angle, true);
    g.setColour (gateOff ? theme::gold().withAlpha (0.32f)
                         : (dim ? theme::gold().withAlpha (0.58f) : theme::activeText()));
    g.strokePath (val, juce::PathStrokeType (2.6f * s));

    if (spec.isLinked && dim)
    {
        float eff = 0.5f;
        float purge = 0.0f;
        if (auto* p = apvts.getRawParameterValue ("CORE_PURGE"))
            purge = p->load();
        if (spec.id == "ADV_HPF_MANUAL") eff = purge;
        else if (spec.id == "ADV_LPF_MANUAL") eff = 1.0f - purge;
        else if (spec.id == "ADV_MID_GAIN") eff = purge * 0.75f;
        juce::Path linkArc;
        linkArc.addCentredArc (cx, cy, rad + 0.2f * s, rad + 0.2f * s, 0.0f,
                               start, start + eff * (end - start), true);
        g.setColour (theme::activeText());
        g.strokePath (linkArc, juce::PathStrokeType (1.6f * s));
    }

    for (int k = 0; k < 5; ++k)
    {
        const float a = start + (end - start) * (float) k / 4.0f;
        const auto p0 = centre.getPointOnCircumference (rad - 1.5f * s, a);
        const auto p1 = centre.getPointOnCircumference (rad + 0.8f * s, a);
        g.setColour (theme::gold().withAlpha (gateOff ? 0.32f : 0.65f));
        g.drawLine ({ p0, p1 }, 1.0f * s);
    }

    const auto tip = centre.getPointOnCircumference (rad * 0.82f, angle);
    g.setColour (gateOff ? juce::Colour (0xff7e7360) : theme::parchment());
    g.drawLine ({ centre, tip }, 1.6f * s);

    if (isRelevant())
    {
        g.setColour (theme::activeText().withAlpha (gateOff ? 0.35f : 1.0f));
        g.fillEllipse (juce::Rectangle<float> (7.0f * s, 7.0f * s)
                           .withCentre ({ r.getRight() - 12.0f * s, 12.0f * s }));
    }

    g.setFont (theme::boldFont (juce::jmax (11.5f, 11.5f * s)));
    g.setColour (gateOff ? juce::Colour (0xff7e7360)
                         : (dim ? juce::Colour (0xff9a8c74) : juce::Colour (0xffe8d8b8)));
    g.drawFittedText (spec.label, (int) r.getX(), (int) (r.getY() + 51.0f * s),
                      (int) r.getWidth(), (int) (12.0f * s),
                      juce::Justification::centred, 1, 0.90f);

    g.setFont (theme::uiBoldFont (juce::jmax (12.0f, 12.2f * s)));
    g.setColour (gateOff ? juce::Colour (0xff7e7360)
                         : (dim ? juce::Colour (0xff9a8c74) : juce::Colour (0xfff4d58d)));
    juce::String vt = valueText();
    g.drawFittedText (vt, (int) r.getX(), (int) (r.getY() + 65.0f * s),
                      (int) r.getWidth(), (int) (13.0f * s),
                      juce::Justification::centred, 1, 0.82f);

    drawLearnFrame (g, r, router.isLearning (paramIndex),
                    router.getCcForParam (paramIndex) >= 0, s);
}

void AdvMiniKnob::unlinkPurgeIfNeeded()
{
    if (spec.id != "ADV_HPF_MANUAL" && spec.id != "ADV_LPF_MANUAL"
        && spec.id != "ADV_MID_GAIN")
        return;
    if (auto* link = apvts.getParameter ("ADV_PURGE_LINK"))
        if (auto* raw = apvts.getRawParameterValue ("ADV_PURGE_LINK"))
            if (raw->load() > 0.5f)
                link->setValueNotifyingHost (0.0f);
}

void AdvMiniKnob::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
    {
        if (e.mods.isShiftDown())
            router.clearParam (paramIndex);
        else if (router.isLearning (paramIndex))
            router.cancelLearn();
        else
            router.armLearn (paramIndex);
        repaint();
        return;
    }

    dragging = true;
    fine = e.mods.isShiftDown();
    dragStartNorm = norm;
    attachment.beginGesture();
    unlinkPurgeIfNeeded();
    repaint();
}

void AdvMiniKnob::mouseDrag (const juce::MouseEvent& e)
{
    if (! dragging)
        return;
    const float range = 150.0f * juce::jmax (0.5f, scale);
    const float dy = (float) (e.getMouseDownY() - e.y);
    setNorm (dragStartNorm + (dy / range) * (fine ? 0.2f : 1.0f), true);
}

void AdvMiniKnob::mouseUp (const juce::MouseEvent&)
{
    if (dragging)
    {
        dragging = false;
        attachment.endGesture();
        apvts.copyState();
        repaint();
    }
}

void AdvMiniKnob::setNorm (float newNorm, bool partOfGesture)
{
    if (param == nullptr)
        return;
    const float denorm = param->convertFrom0to1 (juce::jlimit (0.0f, 1.0f, newNorm));
    if (partOfGesture)
        attachment.setValueAsPartOfGesture (denorm);
    else
        attachment.setValueAsCompleteGesture (denorm);
    repaint();
}

void AdvMiniKnob::mouseDoubleClick (const juce::MouseEvent&)
{
    if (param != nullptr)
    {
        attachment.setValueAsCompleteGesture (
            param->convertFrom0to1 (param->getDefaultValue()));
        apvts.copyState();
    }
}

void AdvMiniKnob::mouseWheelMove (const juce::MouseEvent&,
                                  const juce::MouseWheelDetails& wheel)
{
    if (param == nullptr)
        return;
    attachment.setValueAsCompleteGesture (
        param->convertFrom0to1 (juce::jlimit (0.0f, 1.0f, norm + wheel.deltaY * 0.35f)));
    apvts.copyState();
}

bool AdvMiniKnob::runAutoUnlinkTest()
{
    if (spec.id != "ADV_HPF_MANUAL")
        return false;

    if (auto* link = apvts.getParameter ("ADV_PURGE_LINK"))
        link->setValueNotifyingHost (1.0f);
    apvts.copyState();

    auto* raw = apvts.getRawParameterValue ("ADV_PURGE_LINK");
    if (raw == nullptr || raw->load() <= 0.5f)
        return false;

    attachment.beginGesture();
    unlinkPurgeIfNeeded();
    setNorm (0.62f, true);
    attachment.endGesture();
    apvts.copyState();

    const bool unlinked = raw->load() <= 0.5f;
    apvts.undoManager->undo();
    const bool restored = raw->load() > 0.5f;
    return unlinked && restored;
}

//==============================================================================
AdvTogglePill::AdvTogglePill (juce::AudioProcessorValueTreeState& state,
                              MidiCcRouter& r, const AdvControlSpec& s)
    : apvts (state), router (r), spec (s),
      attachment (*state.getParameter (s.id),
                  [this] (float v) { value = v > 0.5f; repaint(); },
                  state.undoManager)
{
    param = state.getParameter (spec.id);
    paramIndex = router.getParamIndexForId (spec.id);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
}

void AdvTogglePill::setBool (bool on)
{
    if (param != nullptr)
    {
        attachment.setValueAsCompleteGesture (on ? 1.0f : 0.0f);
        apvts.copyState();
    }
}

void AdvTogglePill::paint (juce::Graphics& g)
{
    auto r = getLocalBounds().toFloat();
    const float s = scale;
    drawCard (g, r, s);
    const bool on = value;
    const bool dim = false;
    const float pw = juce::jmin (r.getWidth() - 28.0f * s, 58.0f * s);
    auto pill = juce::Rectangle<float> (pw, 22.0f * s)
                    .withCentre ({ r.getCentreX(), r.getY() + 24.0f * s });
    g.setColour (on ? juce::Colour (0xff3a2b16) : juce::Colour (0xff1d1913));
    g.fillRoundedRectangle (pill, 11.0f * s);
    g.setColour (theme::gold().withAlpha (on ? 0.9f : 0.5f));
    g.drawRoundedRectangle (pill, 11.0f * s, 1.0f * s);
    const float kx = on ? pill.getRight() - 11.0f * s : pill.getX() + 11.0f * s;
    g.setColour (on ? theme::activeText() : juce::Colour (0xff8a8074));
    g.fillEllipse (juce::Rectangle<float> (17.0f * s, 17.0f * s)
                       .withCentre ({ kx, pill.getCentreY() }));

    g.setFont (theme::boldFont (juce::jmax (11.5f, 11.5f * s)));
    g.setColour (dim ? juce::Colour (0xff9a8c74) : juce::Colour (0xffe8d8b8));
    g.drawFittedText (spec.label, (int) r.getX(), (int) (r.getY() + 51.0f * s),
                      (int) r.getWidth(), (int) (12.0f * s),
                      juce::Justification::centred, 1, 0.90f);

    g.setFont (theme::uiBoldFont (juce::jmax (12.0f, 12.2f * s)));
    g.setColour (dim ? juce::Colour (0xff9a8c74) : juce::Colour (0xfff4d58d));
    const auto text = on ? spec.onText : spec.offText;
    g.drawFittedText (text, (int) r.getX(), (int) (r.getY() + 65.0f * s),
                      (int) r.getWidth(), (int) (13.0f * s),
                      juce::Justification::centred, 1, 0.82f);

    drawLearnFrame (g, r, router.isLearning (paramIndex),
                    router.getCcForParam (paramIndex) >= 0, s);
}

void AdvTogglePill::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
    {
        if (e.mods.isShiftDown()) router.clearParam (paramIndex);
        else if (router.isLearning (paramIndex)) router.cancelLearn();
        else router.armLearn (paramIndex);
        repaint();
        return;
    }
    setBool (! value);
}

//==============================================================================
AdvDropdown::AdvDropdown (juce::AudioProcessorValueTreeState& state,
                          MidiCcRouter& r, const AdvControlSpec& s)
    : apvts (state), router (r), spec (s),
      attachment (*state.getParameter (s.id),
                  [this] (float v) { value = (int) std::lround (v); repaint(); },
                  state.undoManager)
{
    param = state.getParameter (spec.id);
    paramIndex = router.getParamIndexForId (spec.id);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
}

void AdvDropdown::setIndex (int index)
{
    if (param != nullptr)
    {
        const int clamped = juce::jlimit (0, juce::jmax (0, spec.choices.size() - 1), index);
        attachment.setValueAsCompleteGesture ((float) clamped);
        apvts.copyState();
    }
}

void AdvDropdown::showMenu()
{
    juce::PopupMenu menu;
    for (int i = 0; i < spec.choices.size(); ++i)
        menu.addItem (i + 1, spec.choices[i], true, i == value);

    juce::Component::SafePointer<AdvDropdown> safe (this);
    menu.showMenuAsync (juce::PopupMenu::Options().withTargetComponent (this),
                        [safe] (int result)
                        {
                            if (safe != nullptr && result > 0)
                                safe->setIndex (result - 1);
                        });
}

void AdvDropdown::paint (juce::Graphics& g)
{
    auto r = getLocalBounds().toFloat();
    const float s = scale;
    drawCard (g, r, s);
    auto box = r.withTrimmedLeft (10.0f * s).withTrimmedRight (10.0f * s)
                  .withY (r.getY() + 10.0f * s).withHeight (28.0f * s);
    const bool dim = spec.id == "ADV_CLEAVE_DIV"
        && apvts.getRawParameterValue ("ADV_BPM_SYNC")->load() <= 0.5f;
    g.setColour (juce::Colour (0xff1d1913));
    g.fillRoundedRectangle (box, 4.0f * s);
    g.setColour (theme::gold().withAlpha (dim ? 0.40f : 0.65f));
    g.drawRoundedRectangle (box, 4.0f * s, 0.9f * s);

    juce::String text = juce::isPositiveAndBelow (value, spec.choices.size())
        ? spec.choices[value] : juce::String();
    g.setFont (theme::uiBoldFont (juce::jmax (12.5f, 12.5f * s)));
    g.setColour (dim ? juce::Colour (0xff9a8c74) : juce::Colour (0xfff4d58d));
    auto tbox = box.reduced (7.0f * s, 0.0f).withTrimmedRight (14.0f * s);
    g.drawFittedText (text, (int) tbox.getX(), (int) tbox.getY(),
                      (int) tbox.getWidth(), (int) tbox.getHeight(),
                      juce::Justification::centredLeft, 1, 0.86f);

    juce::Path chev;
    const auto c = box.getRight() - 12.0f * s;
    chev.startNewSubPath (c - 4.5f * s, box.getCentreY() - 2.8f * s);
    chev.lineTo (c, box.getCentreY() + 2.8f * s);
    chev.lineTo (c + 4.5f * s, box.getCentreY() - 2.8f * s);
    g.setColour (theme::gold().withAlpha (0.85f));
    g.strokePath (chev, juce::PathStrokeType (1.6f * s));

    g.setFont (theme::boldFont (juce::jmax (11.5f, 11.5f * s)));
    g.setColour (dim ? juce::Colour (0xff9a8c74) : juce::Colour (0xffe8d8b8));
    g.drawFittedText (spec.label, (int) r.getX(), (int) (r.getY() + 51.0f * s),
                      (int) r.getWidth(), (int) (12.0f * s),
                      juce::Justification::centred, 1, 0.90f);

    if (dim)
    {
        g.setFont (theme::uiBoldFont (juce::jmax (10.0f, 10.0f * s)));
        g.setColour (juce::Colour (0xff9a8c74));
        g.drawText ("SYNC OFF",
                    juce::Rectangle<float> (r.getRight() - 62.0f * s,
                                            r.getY() + 5.0f * s, 56.0f * s, 10.0f * s),
                    juce::Justification::centredRight, false);
    }

    drawLearnFrame (g, r, router.isLearning (paramIndex),
                    router.getCcForParam (paramIndex) >= 0, s);
}

void AdvDropdown::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
    {
        if (e.mods.isShiftDown()) router.clearParam (paramIndex);
        else if (router.isLearning (paramIndex)) router.cancelLearn();
        else router.armLearn (paramIndex);
        repaint();
        return;
    }
    showMenu();
}

//==============================================================================
AdvNoteStepper::AdvNoteStepper (juce::AudioProcessorValueTreeState& state,
                                MidiCcRouter& r, const AdvControlSpec& s)
    : apvts (state), router (r), spec (s),
      attachment (*state.getParameter (s.id),
                  [this] (float v) { value = (int) std::lround (v); repaint(); },
                  state.undoManager)
{
    param = state.getParameter (spec.id);
    paramIndex = router.getParamIndexForId (spec.id);
    setMouseCursor (juce::MouseCursor::UpDownResizeCursor);
    attachment.sendInitialUpdate();
}

void AdvNoteStepper::paint (juce::Graphics& g)
{
    auto r = getLocalBounds().toFloat();
    const float s = scale;
    drawCard (g, r, s);
    auto box = r.withTrimmedLeft (8.0f * s).withTrimmedRight (8.0f * s)
                  .withY (r.getY() + 20.0f * s).withHeight (36.0f * s);
    g.setColour (juce::Colour (0xff1d1913));
    g.fillRoundedRectangle (box, 4.0f * s);
    g.setColour (theme::gold().withAlpha (0.65f));
    g.drawRoundedRectangle (box, 4.0f * s, 0.9f * s);

    g.setFont (theme::displayFont (juce::jmax (18.0f, 18.0f * s)));
    g.setColour (theme::activeText());
    g.drawText (noteName (value), box.reduced (4.0f * s, 0.0f),
                juce::Justification::centred, false);

    juce::Path up, down;
    const float x = box.getRight() - 10.0f * s;
    up.startNewSubPath (x - 4.0f * s, box.getY() + 15.0f * s);
    up.lineTo (x, box.getY() + 9.0f * s);
    up.lineTo (x + 4.0f * s, box.getY() + 15.0f * s);
    down.startNewSubPath (x - 4.0f * s, box.getBottom() - 15.0f * s);
    down.lineTo (x, box.getBottom() - 9.0f * s);
    down.lineTo (x + 4.0f * s, box.getBottom() - 15.0f * s);
    g.setColour (theme::gold());
    g.strokePath (up, juce::PathStrokeType (1.3f * s));
    g.strokePath (down, juce::PathStrokeType (1.3f * s));

    g.setFont (theme::boldFont (juce::jmax (11.5f, 11.5f * s)));
    g.setColour (juce::Colour (0xffe8d8b8));
    g.drawFittedText (spec.label, (int) r.getX(), (int) (r.getY() + 59.0f * s),
                      (int) r.getWidth(), (int) (12.0f * s),
                      juce::Justification::centred, 1, 0.90f);

    g.setFont (theme::uiBoldFont (juce::jmax (10.0f, 10.0f * s)));
    g.setColour (juce::Colour (0xff9a8c74));
    g.drawText ("MIDI " + juce::String (value),
                juce::Rectangle<float> (r.getRight() - 62.0f * s,
                                        r.getY() + 5.0f * s, 56.0f * s, 10.0f * s),
                juce::Justification::centredRight, false);

    drawLearnFrame (g, r, router.isLearning (paramIndex),
                    router.getCcForParam (paramIndex) >= 0, s);
}

void AdvNoteStepper::setValue (int next, bool complete)
{
    if (param == nullptr)
        return;
    const int clamped = juce::jlimit (0, 127, next);
    if (complete)
        attachment.setValueAsCompleteGesture ((float) clamped);
    else
        attachment.setValueAsPartOfGesture ((float) clamped);
    repaint();
}

void AdvNoteStepper::step (int delta)
{
    if (param == nullptr)
        return;
    setValue (value + delta, true);
    apvts.copyState();
}

void AdvNoteStepper::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
    {
        if (e.mods.isShiftDown()) router.clearParam (paramIndex);
        else if (router.isLearning (paramIndex)) router.cancelLearn();
        else router.armLearn (paramIndex);
        repaint();
        return;
    }
    dragging = true;
    didDrag = false;
    dragStartY = e.position.y;
    dragStartValue = value;
    attachment.beginGesture();
}

void AdvNoteStepper::mouseDrag (const juce::MouseEvent& e)
{
    if (! dragging)
        return;
    const float dy = dragStartY - e.position.y;
    const int steps = (int) std::lround (dy / (12.0f * juce::jmax (0.7f, scale)));
    if (steps != 0)
        didDrag = true;
    if (didDrag)
        setValue (dragStartValue + steps, false);
}

void AdvNoteStepper::mouseUp (const juce::MouseEvent&)
{
    if (! dragging)
        return;
    if (! didDrag)
        setValue (value + (dragStartY < (float) getHeight() * 0.5f ? 1 : -1), false);
    attachment.endGesture();
    apvts.copyState();
    dragging = false;
    didDrag = false;
}

void AdvNoteStepper::mouseWheelMove (const juce::MouseEvent&,
                                     const juce::MouseWheelDetails& wheel)
{
    step (wheel.deltaY > 0.0f ? 1 : -1);
}

//==============================================================================
AdvSegmented::AdvSegmented (juce::AudioProcessorValueTreeState& state,
                            MidiCcRouter& r, const AdvControlSpec& s)
    : apvts (state), router (r), spec (s),
      attachment (*state.getParameter (s.id),
                  [this] (float v) { value = (int) std::lround (v); repaint(); },
                  state.undoManager)
{
    param = state.getParameter (spec.id);
    paramIndex = router.getParamIndexForId (spec.id);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    attachment.sendInitialUpdate();
}

void AdvSegmented::setIndex (int index)
{
    if (param != nullptr)
    {
        attachment.setValueAsCompleteGesture ((float) juce::jlimit (0, 1, index));
        apvts.copyState();
    }
}

void AdvSegmented::paint (juce::Graphics& g)
{
    auto r = getLocalBounds().toFloat();
    const float s = scale;
    drawCard (g, r, s);
    auto box = r.withTrimmedLeft (9.0f * s).withTrimmedRight (9.0f * s)
                  .withY (r.getY() + 10.0f * s).withHeight (36.0f * s);
    const float mid = box.getCentreX();
    g.setColour (juce::Colour (0xff1d1913));
    g.fillRoundedRectangle (box, 4.0f * s);
    g.setColour (theme::gold().withAlpha (0.62f));
    g.drawRoundedRectangle (box, 4.0f * s, 0.9f * s);
    g.setColour (juce::Colour (0xff2b1f13));
    g.fillRect (value == 0 ? box.withWidth (box.getWidth() * 0.5f)
                           : box.withTrimmedLeft (box.getWidth() * 0.5f));
    g.setColour (theme::gold().withAlpha (0.45f));
    g.drawLine (mid, box.getY() + 2.0f * s, mid, box.getBottom() - 2.0f * s, 0.8f * s);

    g.setFont (theme::uiBoldFont (juce::jmax (12.0f, 12.0f * s)));
    const auto arrow = juce::String::fromUTF8 (" \xe2\x86\x92 ");
    for (int i = 0; i < juce::jmin (2, spec.choices.size()); ++i)
    {
        g.setColour (i == value ? theme::activeText() : juce::Colour (0xffcbb996));
        auto half = i == 0 ? box.withWidth (box.getWidth() * 0.5f)
                           : box.withTrimmedLeft (box.getWidth() * 0.5f);
        auto hbox = half.reduced (2.0f * s, 3.0f * s);
        g.drawFittedText (spec.choices[i].replace (arrow, "\n"), (int) hbox.getX(),
                          (int) hbox.getY(), (int) hbox.getWidth(),
                          (int) hbox.getHeight(), juce::Justification::centred, 2, 0.88f);
    }

    g.setFont (theme::boldFont (juce::jmax (11.5f, 11.5f * s)));
    g.setColour (juce::Colour (0xffe8d8b8));
    g.drawFittedText (spec.label, (int) r.getX(), (int) (r.getY() + 56.0f * s),
                      (int) r.getWidth(), (int) (12.0f * s),
                      juce::Justification::centred, 1, 0.90f);

    drawLearnFrame (g, r, router.isLearning (paramIndex),
                    router.getCcForParam (paramIndex) >= 0, s);
}

void AdvSegmented::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
    {
        if (e.mods.isShiftDown()) router.clearParam (paramIndex);
        else if (router.isLearning (paramIndex)) router.cancelLearn();
        else router.armLearn (paramIndex);
        repaint();
        return;
    }
    setIndex (e.x < getWidth() / 2 ? 0 : 1);
}
} // namespace gk
