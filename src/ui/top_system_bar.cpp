#include "top_system_bar.h"
#include "midi_cc_router.h"
#include "plugin_processor.h"
#include "preset_manager.h"
#include "ui_theme.h"
#include "ui_drawing.h"
#include <cmath>

namespace gk
{
namespace
{
float dbToNorm (float db)
{
    const float t = juce::jlimit (0.0f, 1.0f, (db + 48.0f) / 48.0f);
    return std::pow (t, 1.45f);          // -24..0 dB occupies ~63 % of the width
}

void drawChevron (juce::Graphics& g, juce::Rectangle<float> r, bool left, juce::Colour colour)
{
    const float cx = r.getCentreX();
    const float cy = r.getCentreY();
    const float w = r.getHeight() * 0.27f;
    juce::Path p;
    if (left)
    {
        p.startNewSubPath (cx + w * 0.55f, cy - w);
        p.lineTo (cx - w * 0.55f, cy);
        p.lineTo (cx + w * 0.55f, cy + w);
    }
    else
    {
        p.startNewSubPath (cx - w * 0.55f, cy - w);
        p.lineTo (cx + w * 0.55f, cy);
        p.lineTo (cx - w * 0.55f, cy + w);
    }
    g.setColour (colour);
    g.strokePath (p, juce::PathStrokeType (1.5f, juce::PathStrokeType::curved,
                                           juce::PathStrokeType::rounded));
}

void drawFloppy (juce::Graphics& g, juce::Rectangle<float> r, juce::Colour colour)
{
    const float w = r.getWidth() * 0.44f;
    const float h = r.getHeight() * 0.44f;
    juce::Rectangle<float> body (w, h);
    body.setCentre (r.getCentre());
    g.setColour (colour);
    g.drawRoundedRectangle (body, 1.0f, 1.2f);
    juce::Rectangle<float> shutter (body.getWidth() * 0.52f, body.getHeight() * 0.30f);
    shutter.setCentre ({ body.getCentreX(), body.getY() + body.getHeight() * 0.22f });
    g.fillRect (shutter);
    juce::Rectangle<float> label (body.getWidth() * 0.62f, body.getHeight() * 0.34f);
    label.setCentre ({ body.getCentreX(), body.getBottom() - body.getHeight() * 0.20f });
    g.drawRect (label, 0.9f);
}
} // namespace

//==============================================================================
MiniKnob::MiniKnob (juce::AudioProcessorValueTreeState& state, const juce::String& paramId,
                    const juce::String& labelText, int decimalsToShow,
                    const juce::String& suffixText, bool sign,
                    MidiCcRouter* midiRouter)
    : apvts (state), router (midiRouter), paramId (paramId),
      label (labelText), suffix (suffixText),
      decimals (decimalsToShow), showSign (sign),
      attachment (*state.getParameter (paramId),
                  [this] (float v)
                  {
                      value = v;   // denormalised
                      norm = param != nullptr ? param->convertTo0to1 (v) : v;
                      repaint();
                  },
                  state.undoManager)
{
    param = state.getParameter (paramId);
    setMouseCursor (juce::MouseCursor::PointingHandCursor);
    setTooltip (label);
    attachment.sendInitialUpdate();
}

juce::String MiniKnob::displayText() const
{
    float v = value;
    if (decimals == 0)
        v = std::round (v);
    juce::String num (v, decimals);
    if (showSign && v > 0.0f)
        num = "+" + num;
    return label + ": " + num + suffix;
}

void MiniKnob::paint (juce::Graphics& g)
{
    const float side = (float) juce::jmin (getWidth(), getHeight());
    const float radius = side * 0.42f;
    const auto centre = getLocalBounds().toFloat().getCentre();
    const float start = juce::degreesToRadians (-135.0f);
    const float end   = juce::degreesToRadians (135.0f);
    const float angle = start + norm * (end - start);

    juce::Path track;
    track.addCentredArc (centre.x, centre.y, radius, radius, 0.0f, start, end, true);
    g.setColour (juce::Colour (0xff3a3020));
    g.strokePath (track, juce::PathStrokeType (1.2f, juce::PathStrokeType::curved,
                                               juce::PathStrokeType::rounded));

    juce::Path val;
    val.addCentredArc (centre.x, centre.y, radius, radius, 0.0f, start, angle, true);
    g.setColour (theme::gold());
    g.strokePath (val, juce::PathStrokeType (1.6f, juce::PathStrokeType::curved,
                                             juce::PathStrokeType::rounded));

    const float capR = radius * 0.52f;
    g.setColour (juce::Colour (0xff14110d));
    g.fillEllipse (juce::Rectangle<float> (capR * 2.0f, capR * 2.0f).withCentre (centre));
    g.setColour (theme::barOutline().withAlpha (0.8f));
    g.drawEllipse (juce::Rectangle<float> (capR * 2.0f, capR * 2.0f).withCentre (centre), 0.8f);

    const auto tip = centre.getPointOnCircumference (capR * 0.86f, angle);
    g.setColour (theme::activeText());
    g.drawLine ({ centre, tip }, 1.3f);
}

void MiniKnob::setNorm (float newNorm, bool partOfGesture)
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

void MiniKnob::mouseDown (const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu() && router != nullptr)
    {
        const int idx = router->getParamIndexForId (paramId);
        if (e.mods.isShiftDown()) router->clearParam (idx);
        else router->armLearn (idx);
        return;
    }
    dragging = true;
    fine = e.mods.isShiftDown();
    dragStartNorm = norm;
    attachment.beginGesture();
    repaint();
}

void MiniKnob::mouseDrag (const juce::MouseEvent& e)
{
    const float range = 150.0f * juce::jmax (0.5f, designScale);
    const float dy = (float) (e.getMouseDownY() - e.y);
    setNorm (dragStartNorm + (dy / range) * (fine ? 0.2f : 1.0f), true);
}

void MiniKnob::mouseUp (const juce::MouseEvent&)
{
    if (dragging)
    {
        dragging = false;
        attachment.endGesture();
        apvts.copyState();
        repaint();
    }
}

void MiniKnob::mouseDoubleClick (const juce::MouseEvent&)
{
    if (param != nullptr)
    {
        attachment.setValueAsCompleteGesture (param->getDefaultValue());
        apvts.copyState();
    }
}

void MiniKnob::mouseEnter (const juce::MouseEvent&) { hover = true; repaint(); }
void MiniKnob::mouseExit (const juce::MouseEvent&)  { hover = false; repaint(); }

//==============================================================================
class TopSystemBar::BarButton : public juce::Button
{
public:
    enum class Kind { Undo, Redo, ABA, ABB, CopyAB, Prev, Next, Save, Advanced, Lock, Menu };

    BarButton (Kind k, const juce::String& text) : juce::Button (text), kind (k)
    {
        setMouseCursor (juce::MouseCursor::PointingHandCursor);
    }

    void setCache (SpriteMipCache* c) { cache = c; }
    void setActive (bool a) { active = a; repaint(); }
    void setExtraEnabled (bool e) { extraEnabled = e; repaint(); }
    void setFlipLeft (bool f) { flipLeft = f; repaint(); }

    void paintButton (juce::Graphics& g, bool highlighted, bool down) override
    {
        auto area = getLocalBounds().toFloat().reduced (0.5f);
        const bool hot = highlighted || down;
        const bool bare = kind == Kind::Prev || kind == Kind::Next || kind == Kind::CopyAB
                          || kind == Kind::ABA || kind == Kind::ABB;

        if (bare)
        {
            if (hot)
            {
                g.setColour (juce::Colour (0x22e8d5aa));
                g.fillRoundedRectangle (area, 2.0f);
            }
        }
        else
        {
            g.setColour (active ? theme::activeFill()
                                : (hot ? theme::barButton().brighter (0.06f)
                                       : theme::barButton()));
            g.fillRoundedRectangle (area, 3.0f);
            g.setColour (active ? theme::activeText().withAlpha (0.75f) : theme::barOutline());
            g.drawRoundedRectangle (area, 3.0f, 1.0f);
        }

        const auto col = active ? theme::activeText()
                                : (extraEnabled ? theme::parchmentGold()
                                                : theme::parchmentGold().withAlpha (0.40f));

        switch (kind)
        {
            case Kind::Undo:
            case Kind::Redo:
                drawIcon (g, kind == Kind::Undo ? "icon_undo.png" : "icon_redo.png");
                break;
            case Kind::Lock:
                drawIcon (g, active ? "icon_lock_closed.png" : "icon_lock_open.png");
                break;
            case Kind::ABA:
            case Kind::ABB:
            {
                if (active)
                {
                    g.setColour (theme::activeFill());
                    g.fillRoundedRectangle (area.reduced (1.0f), 2.0f);
                }
                g.setFont (theme::boldFont (12.0f));
                g.setColour (active ? theme::activeText() : theme::parchmentGold().withAlpha (0.48f));
                g.drawText (kind == Kind::ABA ? "A" : "B", getLocalBounds(),
                            juce::Justification::centred, false);
                break;
            }
            case Kind::CopyAB:
            {
                // Half the letter height, per the 4C live-review note.
                const auto r = getLocalBounds().toFloat();
                const float cx = r.getCentreX(), cy = r.getCentreY();
                const float hh = 3.0f * juce::jmax (0.8f, (float) getHeight() / 28.0f);
                const float hw = 1.8f * juce::jmax (0.8f, (float) getHeight() / 28.0f);
                juce::Path p;
                if (flipLeft)
                {
                    p.startNewSubPath (cx + hw, cy - hh);
                    p.lineTo (cx - hw, cy);
                    p.lineTo (cx + hw, cy + hh);
                }
                else
                {
                    p.startNewSubPath (cx - hw, cy - hh);
                    p.lineTo (cx + hw, cy);
                    p.lineTo (cx - hw, cy + hh);
                }
                g.setColour (col);
                g.strokePath (p, juce::PathStrokeType (1.2f, juce::PathStrokeType::curved,
                                                       juce::PathStrokeType::rounded));
                break;
            }
            case Kind::Prev: drawChevron (g, getLocalBounds().toFloat(), true, col); break;
            case Kind::Next: drawChevron (g, getLocalBounds().toFloat(), false, col); break;
            case Kind::Save: drawFloppy (g, getLocalBounds().toFloat(), col); break;
            case Kind::Menu:
            {
                g.setColour (col);
                const auto r = getLocalBounds().toFloat();
                for (int i = -1; i <= 1; ++i)
                    g.fillEllipse (juce::Rectangle<float> (2.4f, 2.4f)
                                       .withCentre ({ r.getCentreX() + (float) i * 5.0f,
                                                      r.getCentreY() }));
                break;
            }
            case Kind::Advanced:
                g.setColour (col);
                g.setFont (theme::boldFont (juce::jmax (8.0f, (float) getHeight() * 0.34f)));
                g.drawFittedText ("ADVANCED", getLocalBounds().reduced (4, 0),
                                  juce::Justification::centred, 1, 0.85f);
                break;
        }
    }

private:
    void drawIcon (juce::Graphics& g, const juce::String& file)
    {
        if (cache == nullptr)
            return;
        const float target = (float) getHeight() * 0.64f;
        const float psf = juce::jmax (1.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
        auto img = cache->get (file, target, psf, 2.0f);
        if (! img.isValid())
            return;

        // The padlock PNGs carry generous transparent margins; crop to the
        // alpha bbox so the glyph is ~2x larger while the button frame keeps
        // its padding.
        if (file.contains ("lock"))
        {
            const int iw = img.getWidth(), ih = img.getHeight();
            juce::Image::BitmapData bd (img, juce::Image::BitmapData::readOnly);
            int minX = iw, minY = ih, maxX = -1, maxY = -1;
            for (int y = 0; y < ih; ++y)
                for (int x = 0; x < iw; ++x)
                    if (bd.getPixelColour (x, y).getAlpha() > 8)
                    {
                        minX = juce::jmin (minX, x); maxX = juce::jmax (maxX, x);
                        minY = juce::jmin (minY, y); maxY = juce::jmax (maxY, y);
                    }
            if (maxX > minX && maxY > minY)
                img = img.getClippedImage ({ minX, minY, maxX - minX + 1, maxY - minY + 1 });
        }

        const float maxSide = (float) juce::jmin (getWidth(), getHeight());
        const float fit = file.contains ("lock") ? maxSide * 0.80f : target;
        const float w = juce::jmin (fit, fit * (float) img.getWidth() / (float) img.getHeight());
        const float h = juce::jmin (fit, fit * (float) img.getHeight() / (float) img.getWidth());
        juce::Rectangle<float> dst (w, h);
        dst.setCentre (getLocalBounds().toFloat().getCentre());
        g.setOpacity (extraEnabled ? 1.0f : 0.45f);
        g.setColour (juce::Colours::white);
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImage (img, dst, juce::RectanglePlacement::centred);
        g.setOpacity (1.0f);
    }

    Kind kind;
    SpriteMipCache* cache = nullptr;
    bool active = false;
    bool extraEnabled = true;
    bool flipLeft = false;
};

//==============================================================================
TopSystemBar::TopSystemBar (GlitchKnightProcessor& p, const LayoutData& l,
                            SpriteMipCache& c, MedievalLookAndFeel& laf)
    : processor (p), layout (l), mips (c), lnf (laf)
{
    auto makeButton = [this] (BarButton::Kind kind, const juce::String& text)
    {
        auto* b = new BarButton (kind, text);
        b->setCache (&mips);
        buttons.add (b);
        addAndMakeVisible (b);
        return b;
    };

    undoBtn = makeButton (BarButton::Kind::Undo, "Undo");
    redoBtn = makeButton (BarButton::Kind::Redo, "Redo");
    abA     = makeButton (BarButton::Kind::ABA, "Slot A");
    copyAB  = makeButton (BarButton::Kind::CopyAB, "Copy A to B");
    abB     = makeButton (BarButton::Kind::ABB, "Slot B");
    auto* prevBtn = makeButton (BarButton::Kind::Prev, "Previous preset");
    auto* nextBtn = makeButton (BarButton::Kind::Next, "Next preset");
    auto* saveBtn = makeButton (BarButton::Kind::Save, "Save preset");
    auto* advBtn  = makeButton (BarButton::Kind::Advanced, "Advanced");
    lockBtn = makeButton (BarButton::Kind::Lock, "Mix Lock");
    auto* menuBtn = makeButton (BarButton::Kind::Menu, "Settings");

    undoBtn->onClick = [this] { processor.getUndoManager().undo(); refreshState(); };
    redoBtn->onClick = [this] { processor.getUndoManager().redo(); refreshState(); };
    abA->onClick = [this]
    {
        if (processor.isShowingB())
            processor.toggleAB();
        refreshState();
    };
    abB->onClick = [this]
    {
        if (! processor.isShowingB())
            processor.toggleAB();
        refreshState();
    };
    copyAB->onClick = [this]
    {
        const bool toB = ! processor.isShowingB();
        if (toB)
            processor.copyAToB();
        else
            processor.copyBToA();
        startCopyFlash (toB);
        refreshState();
    };
    prevBtn->onClick = [this] { processor.getPresets().loadPrevious(); refreshState(); };
    nextBtn->onClick = [this] { processor.getPresets().loadNext(); refreshState(); };
    saveBtn->onClick = [this]
    {
        processor.getPresets().savePreset (juce::ModifierKeys::getCurrentModifiers().isShiftDown());
        refreshState();
    };
    advancedBtn = advBtn;
    advBtn->onClick = [this] { if (onAdvancedRequested) onAdvancedRequested(); };
    lockBtn->onClick = [this] { processor.setMixLocked (! processor.isMixLocked()); refreshState(); };
    menuBtn->onClick = [this] { showSettingsMenu(); };

    undoBtn->setTooltip ("Undo  (Ctrl+Z)");
    redoBtn->setTooltip ("Redo  (Ctrl+Shift+Z)");
    abA->setTooltip ("A / B compare: switch to slot A");
    abB->setTooltip ("A / B compare: switch to slot B");
    copyAB->setTooltip ("Copy A to B");
    prevBtn->setTooltip ("Previous preset");
    nextBtn->setTooltip ("Next preset");
    saveBtn->setTooltip ("Save preset  (Shift+Click = Save As)");
    advBtn->setTooltip ("Advanced drawer (Iteration 5B)");
    lockBtn->setTooltip ("Mix Lock: keep SYS_MIX across presets and A/B");
    menuBtn->setTooltip ("Settings");

    presetBox.setTextWhenNothingSelected ("Preset");
    presetBox.setJustificationType (juce::Justification::centredLeft);
    presetBox.setColour (juce::ComboBox::backgroundColourId, theme::barButton());
    presetBox.setColour (juce::ComboBox::textColourId, theme::parchmentGold());
    presetBox.addItemList (processor.getPresets().getPresetNames(), 1);
    presetBox.onChange = [this]
    {
        const int idx = presetBox.getSelectedItemIndex();
        if (idx >= 0)
            processor.getPresets().loadPreset (idx);
        refreshState();
    };
    addAndMakeVisible (presetBox);

    mixKnob = std::make_unique<MiniKnob> (processor.getApvts(), "SYS_MIX", "MIX", 0, "%", false,
                                          &processor.getMidiCcRouter());
    outKnob = std::make_unique<MiniKnob> (processor.getApvts(), "SYS_OUTPUT", "OUT", 1, " dB", true,
                                          &processor.getMidiCcRouter());
    addAndMakeVisible (*mixKnob);
    addAndMakeVisible (*outKnob);

    lastMeterMs = juce::Time::getMillisecondCounterHiRes();
    refreshState();
}

TopSystemBar::~TopSystemBar() = default;

juce::Rectangle<float> TopSystemBar::scaled (const juce::String& id) const
{
    if (const auto* e = layout.findTopBar (id))
        return e->rect * designScale;
    return {};
}

void TopSystemBar::setAdvancedOpen (bool isOpen)
{
    advancedOpen = isOpen;
    if (advancedBtn != nullptr)
        advancedBtn->setActive (isOpen);
    repaint();
}

void TopSystemBar::setDesignScale (float scale)
{
    designScale = scale;
    if (mixKnob) mixKnob->setDesignScale (scale);
    if (outKnob) outKnob->setDesignScale (scale);
    resized();
    repaint();
}

void TopSystemBar::resized()
{
    auto place = [this] (juce::Component& c, const juce::String& id)
    {
        c.setBounds (scaled (id).toNearestInt());
    };

    place (*undoBtn, "undo");
    place (*redoBtn, "redo");

    // A > B cluster derived from the single 44 px "ab" element.
    const auto ab = scaled ("ab");
    const float y = ab.getY(), h = ab.getHeight();
    const float aW = 16.0f * designScale;
    const float cW = 10.0f * designScale;
    const float bW = ab.getWidth() - aW - cW;
    abA->setBounds (juce::Rectangle<float> (ab.getX(), y, aW, h).toNearestInt());
    copyAB->setBounds (juce::Rectangle<float> (ab.getX() + aW, y, cW, h).toNearestInt());
    abB->setBounds (juce::Rectangle<float> (ab.getX() + aW + cW, y, bW, h).toNearestInt());

    place (*buttons[5], "prev");
    place (presetBox, "preset");
    place (*buttons[6], "next");
    place (*buttons[7], "save");
    place (*buttons[8], "advanced");
    place (*mixKnob, "mix_knob");
    place (*lockBtn, "mix_lock");
    place (*outKnob, "out_knob");
    place (*buttons[10], "menu");
}

void TopSystemBar::setLevels (float inDb, float outDb)
{
    const double now = juce::Time::getMillisecondCounterHiRes();
    const float dt = (float) juce::jlimit (0.002, 0.1, (now - lastMeterMs) / 1000.0);
    lastMeterMs = now;

    const float attack = 1.0f - std::exp (-dt / 0.020f);
    const float release = 1.0f - std::exp (-dt / 0.280f);

    auto ballistic = [&] (float& meter, float target)
    {
        target = juce::jlimit (-60.0f, 6.0f, target);
        const float coeff = target > meter ? attack : release;
        meter += (target - meter) * coeff;
    };
    ballistic (meterIn, inDb);
    ballistic (meterOut, outDb);

    if (meterIn >= holdIn - 0.05f) { holdIn = meterIn; holdInMs = now; }
    else if (now - holdInMs > 750.0) holdIn -= 14.0f * dt;
    if (meterOut >= holdOut - 0.05f) { holdOut = meterOut; holdOutMs = now; }
    else if (now - holdOutMs > 750.0) holdOut -= 14.0f * dt;

    if (inDb >= -0.5f)  clipInUntil = now + 1200.0;
    if (outDb >= -0.5f) clipOutUntil = now + 1200.0;

    repaint();
}

void TopSystemBar::snapMetersForSnapshot (float inDb, float outDb)
{
    meterIn = holdIn = inDb;
    meterOut = holdOut = outDb;
    lastMeterMs = juce::Time::getMillisecondCounterHiRes();
    repaint();
}

void TopSystemBar::refreshState()
{
    const auto names = processor.getPresets().getPresetNames();
    if (presetBox.getNumItems() != names.size())
    {
        presetBox.clear (juce::dontSendNotification);
        presetBox.addItemList (names, 1);
    }
    presetBox.setSelectedItemIndex (processor.getPresets().getCurrentIndex(),
                                    juce::dontSendNotification);

    undoBtn->setExtraEnabled (processor.getUndoManager().canUndo());
    redoBtn->setExtraEnabled (processor.getUndoManager().canRedo());

    const bool showingB = processor.isShowingB();
    abA->setActive (! showingB);
    abB->setActive (showingB);
    copyAB->setFlipLeft (showingB);
    copyAB->setTooltip (showingB ? "Copy B to A" : "Copy A to B");
    lockBtn->setActive (processor.isMixLocked());
    if (advancedBtn != nullptr) advancedBtn->setActive (advancedOpen);
    repaint();
}

//==============================================================================
void TopSystemBar::paint (juce::Graphics& g)
{
    const auto bounds = getLocalBounds().toFloat();
    juce::ColourGradient bg (theme::obsidian(), 0.0f, 0.0f,
                             theme::obsidianDark(), 0.0f, bounds.getBottom(), false);
    g.setGradientFill (bg);
    g.fillRect (bounds);

    g.setColour (theme::colourFromString ("#6E5832", theme::gold()));
    g.fillRect (0.0f, bounds.getBottom() - 1.0f, bounds.getWidth(), 1.0f);

    for (const auto& e : layout.topBarElements)
        if (e.divider)
        {
            const auto r = e.rect * designScale;
            g.setColour (theme::divider());
            g.fillRect (r);
        }

    // Single shared frame around the A / copy / B cluster.
    {
        const auto ab = scaled ("ab").reduced (0.5f);
        g.setColour (theme::barOutline());
        g.drawRoundedRectangle (ab, 3.0f, 1.0f);
    }

    drawBrand (g);

    g.setColour (theme::goldMuted());
    g.setFont (theme::boldFont (juce::jmax (7.0f, 8.5f * designScale)));
    for (const auto& [id, text] : std::initializer_list<std::pair<const char*, const char*>> {
             { "mix_label", "MIX" }, { "out_label", "OUT" } })
        g.drawText (text, scaled (id), juce::Justification::centred, false);

    drawMeters (g);
}

void TopSystemBar::drawBrand (juce::Graphics& g)
{
    auto r = scaled ("logo");
    if (r.isEmpty())
        return;

    const bool lit = logoHover || aboutOpen;
    if (lit)
    {
        draw::softShadow (g, r.getCentre(), r.getWidth() * 0.42f, { 0.0f, 1.0f * designScale },
                          r.getWidth() * 0.10f, 0.55f);
        juce::ColourGradient glow (juce::Colour (0xfff6d98e).withAlpha (0.28f),
                                   r.getCentreX(), r.getCentreY(),
                                   juce::Colour (0xfff6d98e).withAlpha (0.0f),
                                   r.getCentreX() + r.getWidth() * 0.55f, r.getCentreY(), true);
        g.setGradientFill (glow);
        g.fillRoundedRectangle (r.expanded (3.0f, 1.0f), 3.0f);
    }

    const auto top = r.getY() + 2.0f * designScale;
    auto small = theme::boldFont (juce::jmax (7.0f, 8.5f * designScale));
    small.setExtraKerningFactor (0.16f);
    g.setFont (small);
    g.setColour (lit ? juce::Colour (0xfff6d98e) : theme::goldMuted());
    g.drawText ("FEDOROV", juce::Rectangle<float> (r.getX(), top, r.getWidth(),
                                                   r.getHeight() * 0.36f),
                juce::Justification::centredLeft, false);

    auto title = theme::displayFont (juce::jmax (10.0f, 14.0f * designScale));
    title.setExtraKerningFactor (0.04f);
    g.setFont (title);
    g.setColour (lit ? juce::Colour (0xfff6d98e) : theme::parchmentGold());
    g.drawText ("GLITCH KNIGHT",
                juce::Rectangle<float> (r.getX(), top + r.getHeight() * 0.34f,
                                        r.getWidth(), r.getHeight() * 0.62f),
                juce::Justification::centredLeft, false);

    if (lit)
    {
        g.setColour (juce::Colour (0xfff6d98e).withAlpha (0.85f));
        g.fillRect (juce::Rectangle<float> (r.getX(), r.getBottom() - 1.5f * designScale,
                                            r.getWidth(), 1.0f * designScale));
    }
}

void TopSystemBar::drawMeters (juce::Graphics& g)
{
    const auto r = scaled ("meter");
    if (r.isEmpty())
        return;

    g.setColour (juce::Colour (0xff1a1713));
    g.fillRoundedRectangle (r, 2.0f);
    g.setColour (theme::divider());
    g.drawRoundedRectangle (r, 2.0f, 1.0f);

    const float s = designScale;
    const float labelW = 14.0f * s;
    const float pad = 3.0f * s;
    const float rowH = 6.0f * s;
    const float gap = 4.0f * s;
    const float totalH = rowH * 2.0f + gap;
    const float y0 = r.getCentreY() - totalH * 0.5f;
    const float barX = r.getX() + labelW + pad;
    const float barW = r.getRight() - pad - barX - 6.0f * s;

    g.setFont (theme::boldFont (juce::jmax (6.0f, 7.5f * s)));

    const struct { const char* label; float db; float hold; bool clip; }
    rows[] = {
        { "IN", meterIn, holdIn, clipInUntil > 0.0 },
        { "OUT", meterOut, holdOut, clipOutUntil > 0.0 }
    };

    const double now = juce::Time::getMillisecondCounterHiRes();

    for (int i = 0; i < 2; ++i)
    {
        const float y = y0 + (float) i * (rowH + gap);
        juce::Rectangle<float> labelR (r.getX() + pad, y, labelW, rowH);
        g.setColour (theme::goldMuted());
        g.drawText (rows[i].label, labelR, juce::Justification::centredLeft, false);

        juce::Rectangle<float> track (barX, y, barW, rowH);
        g.setColour (juce::Colour (0xff2a2118));
        g.fillRoundedRectangle (track, 1.5f);

        const float fillW = barW * dbToNorm (rows[i].db);
        if (fillW > 0.5f)
        {
            juce::Rectangle<float> fill (barX, y, fillW, rowH);
            juce::ColourGradient grad (theme::colourFromString ("#4A3A22", theme::gold()), barX, y,
                                       theme::colourFromString ("#B8322A", theme::cinnabar()),
                                       barX + barW, y, false);
            grad.addColour (0.55, theme::colourFromString ("#C9A24B", theme::gold()));
            g.setGradientFill (grad);
            g.fillRoundedRectangle (fill, 1.5f);
        }

        const float holdX = barX + barW * dbToNorm (rows[i].hold);
        g.setColour (theme::parchmentGold().withAlpha (0.95f));
        g.fillRect (juce::Rectangle<float> (juce::jmax (1.5f, 2.0f * s), rowH)
                        .withCentre ({ holdX, y + rowH * 0.5f }));

        // Clip lamp: ruby when >= -0.5 dBFS within the last 1.2 s.
        const bool clip = (i == 0 ? clipInUntil : clipOutUntil) > now;
        g.setColour (clip ? theme::ledSiege() : juce::Colour (0xff3a2a22));
        g.fillEllipse (juce::Rectangle<float> (3.0f * s, 3.0f * s)
                           .withCentre ({ r.getRight() - 3.0f * s, y + rowH * 0.5f }));
    }
}

void TopSystemBar::drawMiniReadouts (juce::Graphics& g)
{
    auto drawOne = [&] (MiniKnob& knob, const juce::String& id)
    {
        if (! knob.isActive())
            return;
        const auto kr = scaled (id);
        const auto text = knob.displayText();
        auto f = theme::boldFont (juce::jmax (7.0f, 8.0f * designScale));
        const float w = juce::jmax (58.0f * designScale, f.getStringWidthFloat (text) + 10.0f);
        const float h = 12.0f * designScale;
        juce::Rectangle<float> box (w, h);
        box.setCentre ({ kr.getCentreX(), kr.getBottom() + h * 0.5f - 1.0f });
        box = box.constrainedWithin (getLocalBounds().toFloat().reduced (2.0f));
        g.setColour (juce::Colour (0xf0181510));
        g.fillRoundedRectangle (box, 3.0f);
        g.setColour (theme::barOutline());
        g.drawRoundedRectangle (box, 3.0f, 1.0f);
        g.setColour (theme::activeText());
        g.setFont (f);
        g.drawText (text, box, juce::Justification::centred, false);
    };
    drawOne (*mixKnob, "mix_knob");
    drawOne (*outKnob, "out_knob");
}

void TopSystemBar::paintOverChildren (juce::Graphics& g)
{
    drawPresetText (g);
    drawStar (g);
    drawMiniReadouts (g);
    drawCopyFlash (g);
}

void TopSystemBar::drawStar (juce::Graphics& g)
{
    if (! processor.isPresetDirty())
        return;
    auto r = scaled ("preset");
    if (r.isEmpty())
        return;
    const float x = r.getRight() - 27.0f * designScale;
    g.setFont (theme::boldFont (juce::jmax (10.0f, 15.0f * designScale)));
    g.setColour (theme::activeText());
    g.drawText ("*", juce::Rectangle<float> (x - 8.0f, r.getY(), 16.0f, r.getHeight()),
                juce::Justification::centred, false);
}

void TopSystemBar::mouseDown (const juce::MouseEvent& e)
{
    if (scaled ("logo").contains (e.position))
    {
        if (onAboutRequested)
            onAboutRequested();
        return;
    }
    juce::Component::mouseDown (e);
}

void TopSystemBar::mouseMove (const juce::MouseEvent& e)
{
    const bool over = scaled ("logo").contains (e.position);
    if (over != logoHover)
    {
        logoHover = over;
        setMouseCursor (over ? juce::MouseCursor::PointingHandCursor
                             : juce::MouseCursor::NormalCursor);
        repaint();
    }
}

void TopSystemBar::mouseExit (const juce::MouseEvent&)
{
    if (logoHover)
    {
        logoHover = false;
        setMouseCursor (juce::MouseCursor::NormalCursor);
        repaint();
    }
}

juce::String TopSystemBar::elidePreset (const juce::String& text, float maxWidth) const
{
    auto font = theme::bodyFont (juce::jmax (10.0f, 14.0f * designScale));
    if (font.getStringWidthFloat (text) <= maxWidth)
        return text;

    const auto ellipsis = juce::String::fromUTF8 ("\xe2\x80\xa6");
    juce::String out = text;
    while (out.isNotEmpty()
           && font.getStringWidthFloat (out + ellipsis) > maxWidth)
        out = out.dropLastCharacters (1);
    return out + ellipsis;
}

void TopSystemBar::drawPresetText (juce::Graphics& g)
{
    const auto r = scaled ("preset");
    if (r.isEmpty())
        return;

    const float s = designScale;
    // Keep a 34 px reservation for the dropdown chevron + dirty star.
    const float maxW = r.getWidth() - 8.0f * s - 34.0f * s;
    const auto full = presetOverride.isNotEmpty()
                          ? presetOverride
                          : processor.getPresets().getCurrentName();
    const auto shown = elidePreset (full, maxW);

    auto font = theme::bodyFont (juce::jmax (10.0f, 14.0f * s));
    g.setFont (font);
    g.setColour (theme::parchmentGold());
    g.drawText (shown,
                juce::Rectangle<float> (r.getX() + 8.0f * s, r.getY(),
                                        maxW, r.getHeight()),
                juce::Justification::centredLeft, false);
}

void TopSystemBar::startCopyFlash (bool toB)
{
    copyFlashToB = toB;
    copyFlashSnapshot = false;
    copyFlashStart = juce::Time::getMillisecondCounterHiRes();
    if (! isTimerRunning())
        startTimerHz (60);
    repaint();
}

void TopSystemBar::setPresetTextOverrideForSnapshot (const juce::String& text)
{
    presetOverride = text;
    repaint();
}

void TopSystemBar::setCopyFlashForSnapshot (float progress, bool toB)
{
    copyFlashSnapshot = true;
    copyFlashSnapshotProgress = juce::jlimit (0.0f, 1.0f, progress);
    copyFlashToB = toB;
    repaint();
}

void TopSystemBar::timerCallback()
{
    if (copyFlashSnapshot
        || juce::Time::getMillisecondCounterHiRes() - copyFlashStart > 420.0)
    {
        copyFlashStart = 0.0;
        stopTimer();
    }
    repaint();
}

void TopSystemBar::drawCopyFlash (juce::Graphics& g)
{
    float p = 0.0f;
    if (copyFlashSnapshot)
        p = copyFlashSnapshotProgress;
    else if (copyFlashStart > 0.0)
        p = (float) juce::jlimit (0.0, 1.0,
                                  (juce::Time::getMillisecondCounterHiRes() - copyFlashStart) / 420.0);
    if (p <= 0.0f || p >= 1.0f)
        return;

    const auto ab = scaled ("ab");
    const float s = designScale;
    const float aW = 16.0f * s;
    const float bW = ab.getWidth() - aW - 10.0f * s;
    const float ax = ab.getX() + aW * 0.5f;
    const float bx = ab.getRight() - bW * 0.5f;

    const float eased = p * p * (3.0f - 2.0f * p);
    const float x = copyFlashToB ? ax + (bx - ax) * eased : bx + (ax - bx) * eased;
    const float alpha = std::sin (juce::MathConstants<float>::pi * p);

    // Moving alchemical spark + vertical sweep.
    juce::ColourGradient glow (juce::Colour (0xfff6d98e).withAlpha (0.55f * alpha),
                               x, ab.getCentreY(), juce::Colour (0xfff6d98e).withAlpha (0.0f),
                               x + 14.0f * s, ab.getCentreY(), true);
    g.setGradientFill (glow);
    g.fillEllipse (juce::Rectangle<float> (28.0f * s, 28.0f * s)
                       .withCentre ({ x, ab.getCentreY() }));
    g.setColour (juce::Colour (0xfff6d98e).withAlpha (0.45f * alpha));
    g.fillRect (juce::Rectangle<float> (1.0f * s, ab.getHeight() * 0.7f)
                    .withCentre ({ x, ab.getCentreY() }));

    // Source and target slot pulse.
    const auto slotA = juce::Rectangle<float> (ab.getX(), ab.getY(), aW, ab.getHeight());
    const auto slotB = juce::Rectangle<float> (ab.getRight() - bW, ab.getY(), bW, ab.getHeight());
    g.setColour (theme::activeText().withAlpha (0.28f * alpha));
    g.fillRoundedRectangle (slotA.reduced (1.0f), 2.0f);
    g.fillRoundedRectangle (slotB.reduced (1.0f), 2.0f);
}

void TopSystemBar::showSettingsMenu()
{
    juce::PopupMenu menu;
    juce::PopupMenu scales;
    const int current = processor.getUiScalePercent();
    for (const int pct : { 85, 100, 115, 130, 150 })
        scales.addItem ("Scale " + juce::String (pct) + " %", true, pct == current,
                        [this, pct] { if (onScaleRequested) onScaleRequested (pct); });

    menu.addSubMenu ("UI Scale", scales);
    menu.addItem ("Tooltips", true, processor.areTooltipsEnabled(),
                  [this] { if (onTooltipsToggled) onTooltipsToggled (! processor.areTooltipsEnabled()); });
    menu.addSeparator();

    juce::PopupMenu midi;
    const int midiCh = juce::roundToInt (
        processor.getApvts().getRawParameterValue ("SYS_MIDI_CHANNEL")->load());
    for (int ch = 0; ch <= 16; ++ch)
        midi.addItem (ch == 0 ? "Omni" : juce::String (ch), true, ch == midiCh,
                      [this, ch]
                      {
                          if (auto* p = processor.getApvts().getParameter ("SYS_MIDI_CHANNEL"))
                              p->setValueNotifyingHost (p->convertTo0to1 ((float) ch));
                      });
    menu.addSubMenu ("MIDI Channel", midi);

    menu.addSeparator();
    menu.addItem ("Reset to Init", [this] { processor.getPresets().resetToInit(); refreshState(); });

    menu.showMenuAsync (juce::PopupMenu::Options()
                            .withTargetComponent (buttons[10])
                            .withMinimumWidth (170));
}
} // namespace gk
