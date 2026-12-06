#include "advanced_drawer.h"
#include "adv_controls.h"
#include "alchemical_scroll.h"
#include "plugin_processor.h"
#include "midi_cc_router.h"
#include "ui_theme.h"
#include <cmath>
#include <iostream>

namespace gk
{
AdvancedDrawer::AdvancedDrawer (GlitchKnightProcessor& p, MidiCcRouter& r,
                                const AdvancedLayout& l)
    : processor (p), router (r), layout (l)
{
    setVisible (false);
    setOpaque (false);

    for (int ti = 0; ti < layout.getNumTabs(); ++ti)
    {
        const auto& tab = layout.getTab (ti);
        for (const auto& c : tab.controls)
        {
            if (c.type == "info")
                continue;

            juce::Component* comp = nullptr;
            if (c.id == "ADV_MIDI_NOTE_MIN" || c.id == "ADV_MIDI_NOTE_MAX")
                comp = new AdvNoteStepper (processor.getApvts(), router, c);
            else if (c.type == "knob")
                comp = new AdvMiniKnob (processor.getApvts(), router, c, 0);
            else if (c.type == "toggle")
                comp = new AdvTogglePill (processor.getApvts(), router, c);
            else if (c.type == "dropdown")
                comp = new AdvDropdown (processor.getApvts(), router, c);
            else if (c.type == "segmented")
                comp = new AdvSegmented (processor.getApvts(), router, c);

            if (comp != nullptr)
            {
                comp->getProperties().set ("tabIndex", ti);
                comp->getProperties().set ("paramId", c.id);
                controls.add (comp);
                addAndMakeVisible (comp);
                // addAndMakeVisible() forces visibility on; hide non-active tabs
                // explicitly so cards from other tabs never overpaint the active one.
                comp->setVisible (ti == 0);
            }
        }
    }

    const auto& first = layout.getTab (0);
    scroll = std::make_unique<AlchemicalScroll> (processor, first.scrollTitle,
                                                 first.scrollCaption, 0);
    addAndMakeVisible (*scroll);
}

AdvancedDrawer::~AdvancedDrawer() = default;

void AdvancedDrawer::setDesignScale (float s)
{
    scale = juce::jmax (0.1f, s);
    for (auto* c : controls)
    {
        if (auto* k = dynamic_cast<AdvMiniKnob*> (c)) k->setDesignScale (scale);
        else if (auto* t = dynamic_cast<AdvTogglePill*> (c)) t->setDesignScale (scale);
        else if (auto* d = dynamic_cast<AdvDropdown*> (c)) d->setDesignScale (scale);
        else if (auto* n = dynamic_cast<AdvNoteStepper*> (c)) n->setDesignScale (scale);
        else if (auto* sg = dynamic_cast<AdvSegmented*> (c)) sg->setDesignScale (scale);
    }
    if (scroll) scroll->setDesignScale (scale);
    resized();
    repaint();
}

void AdvancedDrawer::setBaseBounds (juce::Rectangle<int> r)
{
    baseBounds = r;
    applyBounds();
}

void AdvancedDrawer::applyBounds()
{
    if (baseBounds.isEmpty())
        return;
    const auto eased = 1.0f - std::pow (1.0f - juce::jlimit (0.0f, 1.0f, progress), 3.0f);
    const int dy = juce::roundToInt ((1.0f - eased) * (float) baseBounds.getHeight());
    setBounds (baseBounds.withY (baseBounds.getY() + dy));
}

void AdvancedDrawer::open (bool animate)
{
    targetOpen = true;
    targetProgress = 1.0f;
    setVisible (true);
    if (! animate)
    {
        progress = 1.0f;
        applyBounds();
        repaint();
        if (onOpenStateChanged) onOpenStateChanged();
        return;
    }
    startTimerHz (60);
    if (onOpenStateChanged) onOpenStateChanged();
}

void AdvancedDrawer::close (bool animate)
{
    targetOpen = false;
    targetProgress = 0.0f;
    if (! animate)
    {
        progress = 0.0f;
        applyBounds();
        setVisible (false);
        if (onOpenStateChanged) onOpenStateChanged();
        return;
    }
    startTimerHz (60);
    if (onOpenStateChanged) onOpenStateChanged();
}

void AdvancedDrawer::toggle()
{
    if (targetOpen) close (true); else open (true);
}

void AdvancedDrawer::setOpenImmediate (bool shouldOpen)
{
    if (shouldOpen) open (false); else close (false);
}

void AdvancedDrawer::timerCallback()
{
    const float step = 1.0f / (0.22f * 60.0f);
    if (progress < targetProgress)
        progress = juce::jmin (targetProgress, progress + step);
    else if (progress > targetProgress)
        progress = juce::jmax (targetProgress, progress - step);

    applyBounds();

    if (std::abs (progress - targetProgress) < 0.001f)
    {
        progress = targetProgress;
        stopTimer();
        if (progress <= 0.001f)
            setVisible (false);
    }
}

juce::Rectangle<float> AdvancedDrawer::localRect (const juce::Rectangle<float>& absRect) const
{
    const auto d = layout.getDrawerBounds();
    return (absRect.translated (-d.getX(), -d.getY())) * scale;
}

juce::Rectangle<float> AdvancedDrawer::designRect (const juce::Rectangle<float>& absRect) const
{
    const auto d = layout.getDrawerBounds();
    return absRect.translated (-d.getX(), -d.getY());
}

void AdvancedDrawer::resized()
{
    for (auto* c : controls)
    {
        const auto* spec = layout.findControl (c->getProperties()["paramId"].toString());
        if (spec == nullptr)
            continue;
        c->setBounds (localRect (spec->bounds).toNearestInt());
    }

    if (scroll)
    {
        scroll->setBounds (localRect (layout.getScrollBounds()).toNearestInt());
        scroll->setDesignScale (scale);
    }
}

void AdvancedDrawer::paint (juce::Graphics& g)
{
    const auto d = layout.getDrawerBounds();
    juce::Graphics::ScopedSaveState st (g);
    g.addTransform (juce::AffineTransform::scale (scale));

    const float w = d.getWidth(), h = d.getHeight();
    juce::ColourGradient bg (juce::Colour (0xff19150f), 0.0f, 0.0f,
                             juce::Colour (0xff0f0c09), 0.0f, h, false);
    g.setGradientFill (bg);
    g.fillRoundedRectangle (0.0f, 0.0f, w, h, 10.0f);
    g.setColour (theme::gold().withAlpha (0.38f));
    g.drawRoundedRectangle (0.5f, 0.5f, w - 1.0f, h - 1.0f, 10.0f, 1.2f);
    g.setColour (theme::gold().withAlpha (0.12f));
    g.drawRoundedRectangle (4.0f, 4.0f, w - 8.0f, h - 8.0f, 7.0f, 0.7f);

    drawHeader (g);
    drawTabs (g);
    drawGroups (g);
    drawInfoCards (g);
}

void AdvancedDrawer::drawHeader (juce::Graphics& g)
{
    const auto& tab = layout.getTab (activeTab);
    const auto d = layout.getDrawerBounds();
    const float hh = layout.getHeaderHeight();

    g.setColour (theme::gold().withAlpha (0.22f));
    g.fillRect (12.0f, hh - 1.0f, d.getWidth() - 24.0f, 0.7f);

    g.setFont (theme::displayFont (17.0f));
    g.setColour (theme::activeText());
    g.drawText (tab.title, 20.0f, 8.0f, 250.0f, 20.0f,
                juce::Justification::centredLeft, false);
    const float tw = theme::displayFont (17.0f).getStringWidthFloat (tab.title);
    const float dx = 20.0f + tw + 9.0f;
    g.setColour (theme::gold().withAlpha (0.30f));
    g.fillRect (dx, 10.0f, 0.8f, 16.0f);
    g.setFont (theme::uiFont (12.0f));
    g.setColour (juce::Colour (0xffd2c2a2));
    g.drawText (tab.subtitle, dx + 9.0f, 8.0f, 560.0f, 20.0f,
                juce::Justification::centredLeft, false);

    auto reset = designRect (layout.getHeaderResetBounds());
    g.setColour (juce::Colour (0xff201c16));
    g.fillRoundedRectangle (reset, 4.0f);
    g.setColour (theme::gold().withAlpha (0.50f));
    g.drawRoundedRectangle (reset, 4.0f, 0.9f);
    g.setFont (theme::uiBoldFont (11.0f));
    g.setColour (juce::Colour (0xffe8d8b8));
    g.drawText ("RESET TAB", reset, juce::Justification::centred, false);

    auto close = designRect (layout.getHeaderCloseBounds());
    g.setColour (juce::Colour (0xff201c16));
    g.fillRoundedRectangle (close, 4.0f);
    g.setColour (theme::gold().withAlpha (0.50f));
    g.drawRoundedRectangle (close, 4.0f, 0.9f);
    // Large, bold cross drawn as two stroked diagonals (stroke 1.8 px).
    const auto cx = close.getCentre();
    const float arm = 5.2f;
    g.setColour (theme::activeText());
    g.drawLine (cx.x - arm, cx.y - arm, cx.x + arm, cx.y + arm, 1.8f);
    g.drawLine (cx.x - arm, cx.y + arm, cx.x + arm, cx.y - arm, 1.8f);
}

void AdvancedDrawer::drawTabs (juce::Graphics& g)
{
    const auto left = layout.getLeftBounds();
    const auto d = layout.getDrawerBounds();
    const float tabH = 60.0f, gap = 3.5f;
    const float x = left.getX() - d.getX();
    const float y0 = left.getY() - d.getY();

    for (int i = 0; i < layout.getNumTabs(); ++i)
    {
        const auto& tab = layout.getTab (i);
        const float y = y0 + (float) i * (tabH + gap);
        const bool on = i == activeTab;
        juce::Rectangle<float> box (x, y, 148.0f, tabH);
        g.setColour (on ? juce::Colour (0xff241f18) : juce::Colour (0xff15110d));
        g.fillRoundedRectangle (box, 5.0f);
        g.setColour (theme::gold().withAlpha (on ? 0.40f : 0.13f));
        g.drawRoundedRectangle (box, 5.0f, 0.9f);
        if (on)
        {
            g.setColour (theme::activeText());
            g.fillRect (x, y + 7.0f, 3.0f, tabH - 14.0f);
        }
        g.setFont (theme::displayFont (13.0f));
        g.setColour (on ? theme::activeText() : juce::Colour (0xff9c8c72));
        g.drawText (tab.number, x + 12.0f, y, 19.0f, tabH,
                    juce::Justification::centredLeft, false);

        auto name = tab.title.fromFirstOccurrenceOf (". ", false, false);
        g.setFont (theme::uiBoldFont (12.8f));
        g.setColour (on ? theme::activeText() : juce::Colour (0xffe4d4b6));
        g.drawFittedText (name, (int) (x + 34.0f), (int) y, 110, (int) tabH,
                          juce::Justification::centredLeft, 2, 0.90f);
    }
}

void AdvancedDrawer::drawGroups (juce::Graphics& g)
{
    const auto& tab = layout.getTab (activeTab);
    const auto d = layout.getDrawerBounds();
    for (const auto& grp : tab.groups)
    {
        const auto r = grp.bounds.translated (-d.getX(), -d.getY());
        g.setFont (theme::uiBoldFont (11.0f));
        g.setColour (theme::colourFromString ("#D8B979", theme::gold()));
        g.drawText (grp.title, r.getX(), r.getY() - 1.0f, r.getWidth(), 13.0f,
                    juce::Justification::centredLeft, false);
        const float tw = theme::uiBoldFont (11.0f).getStringWidthFloat (grp.title);
        g.setColour (theme::gold().withAlpha (0.22f));
        g.fillRect (r.getX() + tw + 8.0f, r.getY() + 8.0f,
                    juce::jmax (0.0f, r.getWidth() - tw - 8.0f), 0.6f);
    }
}

void AdvancedDrawer::drawInfoCards (juce::Graphics& g)
{
    const auto& tab = layout.getTab (activeTab);
    const auto d = layout.getDrawerBounds();
    auto& apvts = processor.getApvts();
    auto raw = [&apvts] (const char* id) -> float
    {
        if (auto* p = apvts.getRawParameterValue (id))
            return p->load();
        return 0.0f;
    };

    for (const auto& c : tab.controls)
    {
        if (c.type != "info")
            continue;
        auto r = c.bounds.translated (-d.getX(), -d.getY());
        g.setColour (juce::Colour (0xff16120d));
        g.fillRoundedRectangle (r, 6.0f);
        g.setColour (theme::gold().withAlpha (0.30f));
        g.drawRoundedRectangle (r, 6.0f, 0.8f);
        g.setColour (theme::gold());
        g.fillRect (r.getX(), r.getY() + 6.0f, 2.5f, r.getHeight() - 12.0f);

        const auto dot = juce::String::fromUTF8 (" \xc2\xb7 ");
        const auto dash = juce::String::fromUTF8 ("\xe2\x80\x93");
        const auto arrow = juce::String::fromUTF8 ("\xe2\x86\x92");
        juce::String title = c.title;
        juce::StringArray lines;

        if (c.id == "info_bpf")
        {
            const float lo = raw ("ADV_BRAIN_BPF_LO");
            const float hi = raw ("ADV_BRAIN_BPF_HI");
            lines.add (juce::String (lo, 0) + " Hz " + dash + " "
                       + juce::String (hi / 1000.0f, 1) + " kHz");
            lines.add ("Brain Sens: " + juce::String (raw ("ADV_BRAIN_SENS"), 0)
                       + "% " + dot + "Attack "
                       + juce::String (raw ("ADV_BRAIN_ATTACK"), 0) + " ms / Rel "
                       + juce::String (raw ("ADV_BRAIN_RELEASE"), 0) + " ms");
        }
        else if (c.id == "info_fb")
        {
            static const char* const shapes[] = { "Tape-Stop", "Pitch-Up",
                                                  "Random-Chop", "Reverse" };
            const int shape = juce::jlimit (0, 3,
                (int) std::lround (raw ("ADV_DRIFT_SHAPE")));
            lines.add ("Loop safety cap <= 0.96");
            lines.add (juce::String ("Active drift: ") + shapes[shape] + dot
                       + "Thru/Duck: " + juce::String (raw ("ADV_THRU_DUCK"), 0) + "%");
        }
        else if (c.id == "info_order")
        {
            static const char* const orders[] = { "I. SCREAM", "II. CYBER",
                                                  "III. SHARD", "IV. FORGE",
                                                  "V. VEIL" };
            const int order = juce::jlimit (0, 4,
                (int) std::lround (raw ("CORE_ORDER")));
            lines.add (juce::String ("Active: ") + orders[order]);
            lines.add ("Gold dot marks controls driving current Order");
        }
        else if (c.id == "info_link")
        {
            const bool linked = raw ("ADV_PURGE_LINK") > 0.5f;
            const float purge = juce::jlimit (0.0f, 1.0f, raw ("CORE_PURGE"));
            if (linked)
            {
                title = "PURGE LINK ACTIVE";
                lines.add ("PURGE " + juce::String (purge * 100.0f, 0) + "% " + arrow
                           + " HPF " + juce::String (30.0f + purge * 250.0f, 0) + " Hz");
                lines.add ("LPF " + juce::String (18.0f - purge * 12.8f, 1)
                           + " kHz" + dot + "Mid +"
                           + juce::String (purge * 4.5f, 1) + " dB");
            }
            else
            {
                title = "MANUAL EQ ACTIVE";
                lines.add ("HPF / LPF / Mid follow their own knobs");
                lines.add ("Drag freely to shape the pick attack");
            }
        }
        else if (c.id == "info_cc")
        {
            lines.add ("Bound: " + juce::String (router.getMappedCount())
                       + " CC " + dot + "Right-click any control to Learn");
            lines.add ("Shift + right-click clears a single CC binding");
        }
        else
        {
            lines.add (c.body);
        }

        const float gap = 4.0f;
        const float contentW = r.getWidth() - 14.0f - 12.0f
                               - (c.id == "info_cc" ? 112.0f : 0.0f);
        // Fit the block inside the card: shrink body from 11.8 px down to the
        // 10 px floor until the wrapped lines + title fit with 4 px air.
        const float lineFactor = contentW < 100.0f ? 1.22f : 1.31f;
        const float titleFactor = contentW < 100.0f ? 1.22f : 1.28f;
        float bodySize = 11.8f;
        float lineH = bodySize * lineFactor;
        float titleSize = juce::jmin (12.5f, bodySize + 0.7f);
        float titleH = titleSize * titleFactor;
        juce::StringArray wrapped;
        for (;;)
        {
            wrapped.clearQuick();
            const auto bodyFont = theme::uiFont (bodySize);
            for (const auto& line : lines)
            {
                juce::String current;
                for (const auto& word : juce::StringArray::fromTokens (line, " ", ""))
                {
                    const auto candidate = current.isEmpty() ? word : current + " " + word;
                    if (bodyFont.getStringWidthFloat (candidate) > contentW
                        && current.isNotEmpty())
                    {
                        wrapped.add (current);
                        current = word;
                    }
                    else
                    {
                        current = candidate;
                    }
                }
                if (current.isNotEmpty())
                    wrapped.add (current);
            }
            const float total = titleH + gap + (float) wrapped.size() * lineH;
            if (total <= r.getHeight() - 10.0f || bodySize <= 10.0f)
                break;
            bodySize -= 0.2f;
            lineH = bodySize * lineFactor;
            titleSize = juce::jmin (12.5f, bodySize + 0.7f);
            titleH = titleSize * titleFactor;
        }
        const auto titleFont = theme::uiBoldFont (titleSize);
        const auto bodyFont = theme::uiFont (bodySize);
        const float bodyH = (float) wrapped.size() * lineH;
        const float totalH = titleH + gap + bodyH;
        float y = r.getY() + juce::jmax (5.0f, (r.getHeight() - totalH) * 0.5f);
        const float x = r.getX() + 14.0f;

        g.setFont (titleFont);
        g.setColour (theme::activeText());
        g.drawText (title, x, y, contentW, titleH,
                    juce::Justification::centredLeft, false);
        y += titleH + gap;
        g.setFont (bodyFont);
        g.setColour (juce::Colour (0xffddd0b6));
        for (const auto& line : wrapped)
        {
            g.drawText (line, x, y, contentW, lineH,
                        juce::Justification::centredLeft, false);
            y += lineH;
        }

        if (c.id == "info_cc")
        {
            const auto btn = clearAllButton();
            g.setColour (juce::Colour (0xff2b1f13));
            g.fillRoundedRectangle (btn, 4.0f);
            g.setColour (theme::gold().withAlpha (0.70f));
            g.drawRoundedRectangle (btn, 4.0f, 0.9f);
            g.setFont (theme::uiBoldFont (11.0f));
            g.setColour (theme::activeText());
            g.drawText ("CLEAR ALL CC", btn, juce::Justification::centred, false);
        }
    }
}

juce::Rectangle<float> AdvancedDrawer::clearAllButton() const
{
    const auto& tab = layout.getTab (activeTab);
    const auto d = layout.getDrawerBounds();
    for (const auto& c : tab.controls)
        if (c.id == "info_cc")
        {
            const auto r = c.bounds.translated (-d.getX(), -d.getY());
            return { r.getRight() - 112.0f, r.getCentreY() - 10.0f, 102.0f, 20.0f };
        }
    return {};
}

void AdvancedDrawer::setActiveTab (int index)
{
    const int next = juce::jlimit (0, layout.getNumTabs() - 1, index);
    if (next == activeTab)
        return;
    activeTab = next;
    const auto& tab = layout.getTab (activeTab);
    if (scroll)
    {
        scroll->setMode (activeTab);
        scroll->setHeader (tab.scrollTitle, tab.scrollCaption);
    }
    for (auto* c : controls)
        c->setVisible ((int) c->getProperties()["tabIndex"] == activeTab);
    repaint();
}

void AdvancedDrawer::resetActiveTab()
{
    auto& apvts = processor.getApvts();
    processor.getUndoManager().beginNewTransaction ("Reset Advanced tab");
    const auto& tab = layout.getTab (activeTab);
    for (const auto& c : tab.controls)
    {
        if (c.type == "info")
            continue;
        if (auto* p = apvts.getParameter (c.id))
            p->setValueNotifyingHost (p->getDefaultValue());
    }
    apvts.copyState();
    refreshFromState();
}

void AdvancedDrawer::refreshFromState()
{
    const int order = (int) processor.getApvts().getRawParameterValue ("CORE_ORDER")->load();
    for (auto* c : controls)
        if (auto* k = dynamic_cast<AdvMiniKnob*> (c))
            k->setActiveOrder (order);
    if (scroll) scroll->refreshFromState();
    repaint();
}

int AdvancedDrawer::getNumMappedCc() const
{
    return router.getMappedCount();
}

bool AdvancedDrawer::runPurgeAutoUnlinkSelfTest()
{
    for (auto* c : controls)
        if (auto* k = dynamic_cast<AdvMiniKnob*> (c))
            if (k->getParamId() == "ADV_HPF_MANUAL")
                return k->runAutoUnlinkTest();
    return false;
}

void AdvancedDrawer::mouseDown (const juce::MouseEvent& e)
{
    const auto p = e.position / juce::jmax (0.01f, scale);

    if (designRect (layout.getHeaderCloseBounds()).contains (p))
    {
        close (true);
        return;
    }
    if (designRect (layout.getHeaderResetBounds()).contains (p))
    {
        resetActiveTab();
        return;
    }
    if (activeTab == 4 && clearAllButton().contains (p))
    {
        router.clearAll();
        repaint();
        return;
    }

    const auto left = layout.getLeftBounds();
    const auto d = layout.getDrawerBounds();
    const float x = left.getX() - d.getX();
    const float y0 = left.getY() - d.getY();
    for (int i = 0; i < layout.getNumTabs(); ++i)
    {
        juce::Rectangle<float> box (x, y0 + (float) i * 63.5f, 148.0f, 60.0f);
        if (box.contains (p))
        {
            setActiveTab (i);
            return;
        }
    }
}
} // namespace gk
