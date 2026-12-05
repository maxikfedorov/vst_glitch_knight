#include "top_system_bar.h"
#include "plugin_processor.h"
#include "preset_manager.h"
#include "ui_theme.h"
#include "ui_drawing.h"

namespace gk
{
namespace
{
float dbToNorm (float db)
{
    return juce::jlimit (0.0f, 1.0f, (db + 24.0f) / 24.0f);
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
    g.strokePath (p, juce::PathStrokeType (1.4f, juce::PathStrokeType::curved,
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

void drawPadlock (juce::Graphics& g, juce::Rectangle<float> r, juce::Colour colour, bool locked)
{
    const float w = r.getWidth() * 0.36f;
    const float h = r.getHeight() * 0.30f;
    juce::Rectangle<float> body (w, h);
    body.setCentre ({ r.getCentreX(), r.getCentreY() + h * 0.30f });
    g.setColour (colour);
    if (locked)
        g.fillRoundedRectangle (body, 1.2f);
    else
        g.drawRoundedRectangle (body, 1.2f, 1.1f);

    const float archW = w * 0.62f;
    juce::Path arch;
    arch.addCentredArc (r.getCentreX(), body.getY(), archW * 0.5f, archW * 0.5f, 0.0f,
                        -juce::MathConstants<float>::pi, 0.0f, true);
    g.strokePath (arch, juce::PathStrokeType (1.2f));
}
} // namespace

//==============================================================================
class TopSystemBar::BarButton : public juce::Button
{
public:
    enum class Kind { Undo, Redo, AB, Prev, Next, Save, Advanced, Lock, Menu };

    BarButton (Kind k, const juce::String& text) : juce::Button (text), kind (k)
    {
        setMouseCursor (juce::MouseCursor::PointingHandCursor);
    }

    void setCache (SpriteMipCache* c) { cache = c; }
    void setActive (bool a) { active = a; repaint(); }
    void setExtraEnabled (bool e) { extraEnabled = e; repaint(); }

    void paintButton (juce::Graphics& g, bool highlighted, bool down) override
    {
        auto area = getLocalBounds().toFloat().reduced (0.5f);
        const bool hot = highlighted || down;
        if (kind == Kind::Prev || kind == Kind::Next)
        {
            g.setColour (hot ? theme::barButton() : juce::Colour (0x00000000));
            g.fillRoundedRectangle (area, 3.0f);
        }
        else
        {
            g.setColour (active ? theme::activeFill()
                                : (hot ? theme::barButton().brighter (0.06f)
                                       : theme::barButton()));
            g.fillRoundedRectangle (area, 3.0f);
        }
        g.setColour (active ? theme::activeText().withAlpha (0.75f) : theme::barOutline());
        g.drawRoundedRectangle (area, 3.0f, 1.0f);

        const auto col = active ? theme::activeText()
                                : (extraEnabled ? theme::parchmentGold()
                                                : theme::parchmentGold().withAlpha (0.35f));

        switch (kind)
        {
            case Kind::Undo:
            case Kind::Redo:
                drawIcon (g, kind == Kind::Undo ? "icon_undo.png" : "icon_redo.png", col);
                break;
            case Kind::AB:
            {
                g.setFont (theme::boldFont (12.0f));
                const auto r = getLocalBounds().toFloat();
                const float mid = r.getCentreX();
                g.setColour (active == false ? theme::activeText() : theme::parchmentGold().withAlpha (0.45f));
                g.drawText ("A", r.withTrimmedRight (r.getWidth() * 0.55f), juce::Justification::centred);
                g.setColour (theme::parchmentGold().withAlpha (0.45f));
                g.drawText ("|", r, juce::Justification::centred);
                g.setColour (active ? theme::activeText() : theme::parchmentGold());
                g.drawText ("B", r.withTrimmedLeft (r.getWidth() * 0.55f), juce::Justification::centred);
                juce::ignoreUnused (mid);
                break;
            }
            case Kind::Prev: drawChevron (g, getLocalBounds().toFloat(), true, col); break;
            case Kind::Next: drawChevron (g, getLocalBounds().toFloat(), false, col); break;
            case Kind::Save: drawFloppy (g, getLocalBounds().toFloat(), col); break;
            case Kind::Lock: drawPadlock (g, getLocalBounds().toFloat(), active ? theme::activeText() : col, active); break;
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
    void drawIcon (juce::Graphics& g, const juce::String& file, juce::Colour tint)
    {
        if (cache == nullptr)
            return;
        const float target = (float) getHeight() * 0.64f;
        const float psf = juce::jmax (1.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
        auto img = cache->get (file, target * 1.6f, psf);
        if (! img.isValid())
            return;
        const float w = target;
        const float h = target * (float) img.getHeight() / (float) img.getWidth();
        juce::Rectangle<float> dst (w, h);
        dst.setCentre (getLocalBounds().toFloat().getCentre());
        g.setOpacity (extraEnabled ? 1.0f : 0.45f);
        g.drawImage (img, dst, juce::RectanglePlacement::centred);
        g.setOpacity (1.0f);
        juce::ignoreUnused (tint);
    }

    Kind kind;
    SpriteMipCache* cache = nullptr;
    bool active = false;
    bool extraEnabled = true;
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
    abBtn   = makeButton (BarButton::Kind::AB, "A|B");
    auto* prevBtn = makeButton (BarButton::Kind::Prev, "Previous preset");
    auto* nextBtn = makeButton (BarButton::Kind::Next, "Next preset");
    auto* saveBtn = makeButton (BarButton::Kind::Save, "Save preset");
    auto* advBtn  = makeButton (BarButton::Kind::Advanced, "Advanced");
    lockBtn = makeButton (BarButton::Kind::Lock, "Mix Lock");
    auto* menuBtn = makeButton (BarButton::Kind::Menu, "Settings");

    undoBtn->onClick = [this] { processor.getUndoManager().undo(); refreshState(); };
    redoBtn->onClick = [this] { processor.getUndoManager().redo(); refreshState(); };
    abBtn->onClick = [this] { processor.toggleAB(); refreshState(); };
    prevBtn->onClick = [this] { processor.getPresets().loadPrevious(); refreshState(); };
    nextBtn->onClick = [this] { processor.getPresets().loadNext(); refreshState(); };
    saveBtn->onClick = [this]
    {
        processor.getPresets().savePreset (juce::ModifierKeys::getCurrentModifiers().isShiftDown());
        refreshState();
    };
    advBtn->onClick = [] {};   // hook for Iteration 5B
    lockBtn->onClick = [this] { processor.setMixLocked (! processor.isMixLocked()); refreshState(); };
    menuBtn->onClick = [this] { showSettingsMenu(); };

    undoBtn->setTooltip ("Undo  (Ctrl+Z)");
    redoBtn->setTooltip ("Redo  (Ctrl+Shift+Z)");
    abBtn->setTooltip ("A / B compare slots");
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

    mixKnob.setSliderStyle (juce::Slider::RotaryHorizontalVerticalDrag);
    mixKnob.setTextBoxStyle (juce::Slider::NoTextBox, false, 0, 0);
    mixKnob.setTooltip ("Global Mix");
    addAndMakeVisible (mixKnob);

    outKnob.setSliderStyle (juce::Slider::RotaryHorizontalVerticalDrag);
    outKnob.setTextBoxStyle (juce::Slider::NoTextBox, false, 0, 0);
    outKnob.setTooltip ("Global Output");
    addAndMakeVisible (outKnob);

    updateAttachments();
    refreshState();
}

TopSystemBar::~TopSystemBar() = default;

void TopSystemBar::updateAttachments()
{
    mixAtt = std::make_unique<juce::AudioProcessorValueTreeState::SliderAttachment> (
        processor.getApvts(), "SYS_MIX", mixKnob);
    outAtt = std::make_unique<juce::AudioProcessorValueTreeState::SliderAttachment> (
        processor.getApvts(), "SYS_OUTPUT", outKnob);
}

juce::Rectangle<float> TopSystemBar::scaled (const juce::String& id) const
{
    if (const auto* e = layout.findTopBar (id))
        return e->rect * designScale;
    return {};
}

void TopSystemBar::setDesignScale (float scale)
{
    designScale = scale;
    resized();
    repaint();
}

void TopSystemBar::resized()
{
    auto place = [this] (juce::Component& c, const juce::String& id)
    {
        const auto r = scaled (id);
        c.setBounds (r.toNearestInt());
    };

    if (buttons.size() >= 9)
    {
        place (*undoBtn, "undo");
        place (*redoBtn, "redo");
        place (*abBtn, "ab");
        place (*buttons[3], "prev");
        place (presetBox, "preset");
        place (*buttons[4], "next");
        place (*buttons[5], "save");
        place (*buttons[6], "advanced");
        place (mixKnob, "mix_knob");
        place (*lockBtn, "mix_lock");
        place (outKnob, "out_knob");
        place (*buttons[8], "menu");
    }
}

void TopSystemBar::setLevels (float inDb, float outDb)
{
    const double now = juce::Time::getMillisecondCounterHiRes();
    auto smooth = [] (float current, float target, float coeff)
    {
        return current + (target - current) * coeff;
    };
    const float inTarget = juce::jlimit (-60.0f, 3.0f, inDb);
    const float outTarget = juce::jlimit (-60.0f, 3.0f, outDb);

    meterIn = smooth (meterIn, inTarget, 0.55f);
    meterOut = smooth (meterOut, outTarget, 0.55f);

    if (meterIn >= holdIn || now - holdInMs > 1200.0)
    {
        holdIn = meterIn;
        holdInMs = now;
    }
    else
    {
        holdIn -= 0.35f;
    }
    if (meterOut >= holdOut || now - holdOutMs > 1200.0)
    {
        holdOut = meterOut;
        holdOutMs = now;
    }
    else
    {
        holdOut -= 0.35f;
    }
    repaint();
}

void TopSystemBar::snapMetersForSnapshot (float inDb, float outDb)
{
    meterIn = holdIn = inDb;
    meterOut = holdOut = outDb;
    repaint();
}

void TopSystemBar::refreshState()
{
    if (auto* p = processor.getApvts().getParameter ("SYS_MIX"))
        juce::ignoreUnused (p);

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
    abBtn->setActive (processor.isShowingB());
    lockBtn->setActive (processor.isMixLocked());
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

    drawBrand (g);

    g.setColour (theme::goldMuted());
    g.setFont (theme::boldFont (juce::jmax (7.0f, 9.0f * designScale)));
    for (const auto& [id, text] : std::initializer_list<std::pair<const char*, const char*>> {
             { "mix_label", "MIX" }, { "out_label", "OUT" } })
    {
        const auto r = scaled (id);
        g.drawText (text, r, juce::Justification::centred, false);
    }

    drawMeters (g);
}

void TopSystemBar::drawBrand (juce::Graphics& g)
{
    auto r = scaled ("logo");
    if (r.isEmpty())
        return;
    const auto centreY = r.getCentreY();
    const float h = juce::jmax (9.0f, 12.5f * designScale);

    auto fBold = theme::boldFont (h);
    auto fReg  = theme::bodyFont (h * 0.92f);
    const juce::String brand = "FEDOROV";
    const juce::String title = "GLITCH KNIGHT";

    const float w1 = fBold.getStringWidthFloat (brand);
    const float gap = 9.0f * designScale;

    juce::Graphics::ScopedSaveState save (g);
    g.setFont (fBold);
    g.setColour (aboutOpen ? theme::activeText() : theme::parchmentGold());
    g.drawText (brand, juce::Rectangle<float> (r.getX(), centreY - h, w1 + 2.0f, h * 2.0f),
                juce::Justification::centredLeft, false);

    g.setFont (fReg);
    g.setColour (theme::goldMuted());
    g.drawText (title, juce::Rectangle<float> (r.getX() + w1 + gap, centreY - h,
                                               r.getWidth() - w1 - gap, h * 2.0f),
                juce::Justification::centredLeft, false);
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
    const float labelW = 13.0f * s;
    const float pad = 3.0f * s;
    const float rowH = 6.0f * s;
    const float gap = 4.0f * s;
    const float totalH = rowH * 2.0f + gap;
    const float y0 = r.getCentreY() - totalH * 0.5f;
    const float barX = r.getX() + labelW + pad;
    const float barW = r.getRight() - pad - barX;

    g.setFont (theme::boldFont (juce::jmax (6.0f, 7.5f * s)));

    const struct { const char* label; float db; float hold; } rows[] = {
        { "IN", meterIn, holdIn }, { "OUT", meterOut, holdOut } };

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
        g.setColour (theme::parchmentGold().withAlpha (0.9f));
        g.fillRect (juce::Rectangle<float> (juce::jmax (1.5f, 2.0f * s), rowH)
                        .withCentre ({ holdX, y + rowH * 0.5f }));
    }
}

void TopSystemBar::paintOverChildren (juce::Graphics& g)
{
    drawStar (g);
}

void TopSystemBar::drawStar (juce::Graphics& g)
{
    if (! processor.isPresetDirty())
        return;
    auto r = scaled ("preset");
    if (r.isEmpty())
        return;
    // 16 px from the dropdown chevron, vertically centred.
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

    menu.addItem ("Copy A \xe2\x86\x92 B", [this] { processor.copyAToB(); });
    menu.addItem ("Copy B \xe2\x86\x92 A", [this] { processor.copyBToA(); });
    menu.addSeparator();
    menu.addItem ("Reset to Init", [this] { processor.getPresets().resetToInit(); refreshState(); });

    menu.showMenuAsync (juce::PopupMenu::Options()
                            .withTargetComponent (buttons[8])
                            .withMinimumWidth (170));
}
} // namespace gk
