#include "plugin_editor.h"
#include "plugin_processor.h"
#include "preset_manager.h"
#include "calibrated_knob.h"
#include "order_rotary_switch.h"
#include "toggle_switch_3way.h"
#include "footswitch_button.h"
#include "glow_led.h"
#include "midi_cc_router.h"
#include "alchemical_scroll.h"
#include "ui_theme.h"
#include "ui_drawing.h"
#include "BinaryData.h"
#include <cmath>

namespace gk
{
/** Snapshot-only preset dropdown preview using the real UI fonts/colours. */
class PresetDropdownPreview : public juce::Component
{
public:
    void setContent (const juce::StringArray& items, int activeIndex, float scale)
    {
        names = items;
        active = activeIndex;
        designScale = scale;
        repaint();
    }

    int preferredHeight() const
    {
        return juce::roundToInt ((float) names.size() * 20.0f * designScale + 8.0f * designScale);
    }

    void paint (juce::Graphics& g) override
    {
        auto r = getLocalBounds().toFloat().reduced (0.5f);
        g.setColour (juce::Colour (0xf0161410));
        g.fillRoundedRectangle (r, 4.0f);
        g.setColour (theme::barOutline());
        g.drawRoundedRectangle (r, 4.0f, 1.0f);

        auto font = theme::bodyFont (juce::jmax (10.0f, 13.0f * designScale));
        g.setFont (font);
        const float rowH = 20.0f * designScale;
        float y = 4.0f * designScale;
        for (int i = 0; i < names.size(); ++i)
        {
            juce::Rectangle<float> row (4.0f * designScale, y,
                                        r.getWidth() - 8.0f * designScale, rowH);
            if (i == active)
            {
                g.setColour (theme::activeFill());
                g.fillRoundedRectangle (row, 3.0f);
            }
            g.setColour (i == active ? theme::activeText() : theme::parchmentGold());
            g.drawText (names[i], row.reduced (8.0f * designScale, 0.0f),
                        juce::Justification::centredLeft, false);
            y += rowH;
        }
    }

private:
    juce::StringArray names;
    int active = 0;
    float designScale = 1.0f;
};

GlitchKnightEditor::GlitchKnightEditor (GlitchKnightProcessor& p)
    : AudioProcessorEditor (&p),
      processor (p),
      layout (LayoutData::instance()),
      bar (p, LayoutData::instance(), mips, lnf)
{
    setOpaque (true);
    setLookAndFeel (&lnf);

    mips.loadAll();
    backdrop = juce::ImageFileFormat::loadFrom (BinaryData::backdrop_4x3_jpg,
                                               (size_t) BinaryData::backdrop_4x3_jpgSize);
    bodyImage = juce::ImageFileFormat::loadFrom (BinaryData::pedal_body_png,
                                                (size_t) BinaryData::pedal_body_pngSize);

    // --- five white knobs -------------------------------------------------
    for (const auto& spec : layout.controls)
    {
        if (spec.id == "CORE_WRATH" || spec.id == "CORE_DISCORD" || spec.id == "CORE_CLEAVE"
            || spec.id == "CORE_DECAY" || spec.id == "CORE_PURGE")
        {
            auto* k = new CalibratedKnob (processor.getApvts(), spec, mips);
            knobs.add (k);
            addAndMakeVisible (k);
        }
    }

    if (const auto* spec = layout.find ("CORE_ORDER"))
    {
        orderSwitch = std::make_unique<OrderRotarySwitch> (processor.getApvts(), *spec, mips);
        addAndMakeVisible (*orderSwitch);
    }
    if (const auto* spec = layout.find ("CORE_INSTINCT"))
    {
        instinct = std::make_unique<ToggleSwitch3Way> (processor.getApvts(), *spec, mips);
        addAndMakeVisible (*instinct);
    }
    processor.getPresets().onPresetLoaded = [this]
    {
        if (instinct != nullptr)
            instinct->snapAnimationToTarget();
    };
    if (const auto* spec = layout.find ("CORE_ENGAGE"))
    {
        engage = std::make_unique<FootswitchButton> (processor.getApvts(), *spec, mips, true);
        addAndMakeVisible (*engage);
    }
    if (const auto* spec = layout.find ("CORE_SIEGE"))
    {
        siege = std::make_unique<FootswitchButton> (processor.getApvts(), *spec, mips, false,
                                                    "ADV_SIEGE_LATCH");
        addAndMakeVisible (*siege);
    }

    // --- LEDs -------------------------------------------------------------
    for (const auto& spec : layout.leds)
    {
        auto* led = new GlowLed (spec.onColour, spec.coreColour);
        led->setName (spec.id);
        leds.add (led);
        addAndMakeVisible (led);
    }

    addAndMakeVisible (bar);

    spotlight = std::make_unique<SpotlightOverlay> (advLayout, 0);
    addChildComponent (*spotlight);
    spotlight->setVisible (false);

    advanced = std::make_unique<AdvancedDrawer> (processor, processor.getMidiCcRouter(), advLayout);
    addChildComponent (*advanced);
    advanced->onOpenStateChanged = [this]
    {
        const bool open = advanced->isOpen();
        bar.setAdvancedOpen (open);
        spotlight->setVisible (open);
        if (open)
        {
            advanced->toFront (false);
            spotlight->toFront (false);
            advanced->toFront (false);
        }
    };

    bar.onAdvancedRequested = [this]
    {
        advanced->toggle();
        const bool open = advanced->isOpen();
        bar.setAdvancedOpen (open);
        spotlight->setVisible (open);
        if (open)
        {
            advanced->toFront (false);
            spotlight->toFront (false);
            advanced->toFront (false);
        }
        repaint();
    };

    addChildComponent (about);

    presetPreview = std::make_unique<PresetDropdownPreview>();
    addChildComponent (*presetPreview);

    bar.onAboutRequested = [this] { showAbout (true); };
    bar.onScaleRequested = [this] (int percent) { setUiScalePercent (percent); };
    bar.onTooltipsToggled = [this] (bool enabled)
    {
        processor.setTooltipsEnabled (enabled);
        updateTooltipWindow();
    };

    about.onDismiss = [this] { showAbout (false); };

    setConstrainer (nullptr);
    setResizable (false, false);          // last policy call, see AGENTS.md
    setUiScalePercent (processor.getUiScalePercent());
    jassert (! isResizable());

    updateTooltipWindow();
    startTimerHz (60);
}

GlitchKnightEditor::~GlitchKnightEditor()
{
    stopTimer();
    processor.getPresets().onPresetLoaded = nullptr;
    setLookAndFeel (nullptr);
}

void GlitchKnightEditor::updateTooltipWindow()
{
    if (processor.areTooltipsEnabled())
    {
        if (tooltip == nullptr)
        {
            tooltip = std::make_unique<juce::TooltipWindow> (this, 650);
            // Non-opaque so the rounded LAF card never shows square black corners.
            tooltip->setOpaque (false);
        }
    }
    else
    {
        tooltip.reset();
    }
}

float GlitchKnightEditor::designScale() const
{
    return (float) getWidth() / (float) baseWidth;
}

void GlitchKnightEditor::setUiScale (float scale)
{
    const auto s = juce::jlimit (0.85f, 1.50f, scale);
    setSize (juce::roundToInt ((float) baseWidth * s),
             juce::roundToInt ((float) baseHeight * s));
}

void GlitchKnightEditor::setUiScalePercent (int percent)
{
    static const int allowed[] = { 85, 100, 115, 130, 150 };
    int chosen = 100;
    for (const int a : allowed)
        if (a == percent)
            chosen = a;
    processor.setUiScalePercent (chosen);
    setUiScale ((float) chosen / 100.0f);
    resized();
    repaint();
}

void GlitchKnightEditor::resized()
{
    const float s = designScale();

    bar.setDesignScale (s);
    bar.setBounds (0, 0, getWidth(), juce::roundToInt (layout.topBarHeight * s));

    // Re-place every control from the layout contract.
    int knobIndex = 0;
    for (const auto& spec : layout.controls)
    {
        if (spec.id == "CORE_WRATH" || spec.id == "CORE_DISCORD" || spec.id == "CORE_CLEAVE"
            || spec.id == "CORE_DECAY" || spec.id == "CORE_PURGE")
        {
            if (knobIndex < knobs.size())
            {
                const float side = spec.visualDiameter * 2.0f * s;
                auto* k = knobs[knobIndex++];
                k->setBounds (juce::Rectangle<float> (side, side)
                                  .withCentre (spec.center * s).toNearestInt());
                k->setDesignScale (s);
            }
        }
        else if (spec.id == "CORE_ORDER" && orderSwitch != nullptr)
        {
            const float side = spec.visualDiameter * 2.0f * s;
            orderSwitch->setBounds (juce::Rectangle<float> (side, side)
                                        .withCentre (spec.center * s).toNearestInt());
            orderSwitch->setDesignScale (s);
        }
        else if (spec.id == "CORE_INSTINCT" && instinct != nullptr)
        {
            const float side = spec.spriteSize * s;
            const float extra = 132.0f * s;   // covers the baked captions
            juce::Rectangle<float> r (side + extra, side);
            r.setPosition (spec.center.x * s - side * 0.5f,
                           spec.center.y * s - side * 0.5f);
            instinct->setBounds (r.toNearestInt());
            instinct->setDesignScale (s);
            instinct->setExtraHitWidth (extra);
        }
        else if (spec.id == "CORE_ENGAGE" && engage != nullptr)
        {
            const float side = spec.spriteSize * s;
            engage->setBounds (juce::Rectangle<float> (side, side)
                                   .withCentre (spec.center * s).toNearestInt());
            engage->setDesignScale (s);
        }
        else if (spec.id == "CORE_SIEGE" && siege != nullptr)
        {
            const float side = spec.spriteSize * s;
            siege->setBounds (juce::Rectangle<float> (side, side)
                                  .withCentre (spec.center * s).toNearestInt());
            siege->setDesignScale (s);
        }
    }

    for (int i = 0; i < leds.size() && i < (int) layout.leds.size(); ++i)
    {
        const auto& led = layout.leds[(size_t) i];
        const float side = led.glowRadius * 2.0f * s;
        leds[i]->setBounds (juce::Rectangle<float> (side, side)
                                .withCentre (led.center * s).toNearestInt());
        leds[i]->setLensRadiusFraction (led.rLens / led.glowRadius);
    }

    spotlight->setBounds (getLocalBounds());
    spotlight->setDesignScale (s);
    advanced->setDesignScale (s);
    const auto d = advLayout.getDrawerBounds();
    advanced->setBaseBounds (juce::Rectangle<int> (
        juce::roundToInt (d.getX() * s), juce::roundToInt (d.getY() * s),
        juce::roundToInt (d.getWidth() * s), juce::roundToInt (d.getHeight() * s)));

    about.setBounds (getLocalBounds());

    if (presetPreview->isVisible())
    {
        const auto presetRect = layout.findTopBar ("preset")->rect * s;
        const int h = presetPreview->preferredHeight();
        presetPreview->setBounds (juce::roundToInt (presetRect.getX()),
                                  juce::roundToInt (presetRect.getBottom() + 2.0f * s),
                                  juce::roundToInt (presetRect.getWidth()), h);
    }

    rebuildBackgroundCache();
}

float GlitchKnightEditor::physicalScale() const
{
    return juce::jmax (1.0f, getApproximateScaleFactorForComponent (this));
}

void GlitchKnightEditor::rebuildBackgroundCache()
{
    const float psf = physicalScale();
    const int w = juce::jmax (1, juce::roundToInt ((float) getWidth() * psf));
    const int h = juce::jmax (1, juce::roundToInt ((float) getHeight() * psf));
    if (w == cacheW && h == cacheH && std::abs (psf - cachePsf) < 0.01f)
        return;
    cacheW = w; cacheH = h; cachePsf = psf;

    if (backdrop.isValid())
        backdropCache = backdrop.rescaled (w, h, juce::Graphics::highResamplingQuality);
    if (bodyImage.isValid())
    {
        const auto dst = layout.bodyRect * designScale();
        bodyCache = bodyImage.rescaled (
            juce::jmax (1, juce::roundToInt (dst.getWidth() * psf)),
            juce::jmax (1, juce::roundToInt (dst.getHeight() * psf)),
            juce::Graphics::highResamplingQuality);
    }
}

void GlitchKnightEditor::paint (juce::Graphics& g)
{
    g.fillAll (juce::Colour (0xff0b0a08));

    const float s = designScale();
    const auto full = getLocalBounds().toFloat();

    const auto& bgImg = backdropCache.isValid() ? backdropCache : backdrop;
    if (bgImg.isValid())
    {
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImage (bgImg, full, juce::RectanglePlacement::stretchToFit);
    }

    if (bodyCache.isValid() || bodyImage.isValid())
    {
        const auto dst = layout.bodyRect * s;
        // Soft contact shadow under the enclosure.
        draw::softShadow (g, dst.getCentre(), dst.getWidth() * 0.33f,
                          { 6.0f * s, 10.0f * s }, dst.getWidth() * 0.18f, 0.55f);
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        if (bodyCache.isValid())
            g.drawImage (bodyCache, dst, juce::RectanglePlacement::stretchToFit, false);
        else
            g.drawImage (bodyImage, dst, juce::RectanglePlacement::stretchToFit, false);
    }
}

void GlitchKnightEditor::updateIndicators()
{
    const bool engageOn = processor.getApvts().getRawParameterValue ("CORE_ENGAGE")->load() > 0.5f;
    const bool siegeOn = processor.getApvts().getRawParameterValue ("CORE_SIEGE")->load() > 0.5f;

    for (auto* led : leds)
    {
        if (led->getName() == "CORE_SIEGE")
            led->setOn (siegeOn);
        else
            led->setOn (engageOn);
    }
}

void GlitchKnightEditor::timerCallback()
{
    ++ticks;
    updateIndicators();
    bar.setLevels (processor.getMeterInDb(), processor.getMeterOutDb());

    if (ticks % 6 == 0)
        bar.refreshState();
    if (advanced != nullptr && advanced->isOpen() && ticks % 10 == 0)
    {
        advanced->refreshFromState();
        spotlight->setActiveTab (advanced->getActiveTab());
    }
}

void GlitchKnightEditor::updateIndicatorsForSnapshot()
{
    updateIndicators();
    bar.refreshState();
}

bool GlitchKnightEditor::keyPressed (const juce::KeyPress& key)
{
    if (key.getKeyCode() == juce::KeyPress::escapeKey)
    {
        if (advanced != nullptr && advanced->isOpen())
        {
            advanced->close (true);
            bar.setAdvancedOpen (false);
            spotlight->setVisible (false);
            return true;
        }
        if (about.isVisible())
        {
            showAbout (false);
            return true;
        }
    }
    if (key.getModifiers().isCommandDown())
    {
        if (key.getKeyCode() == 'Z' || key.getKeyCode() == 'z')
        {
            if (key.getModifiers().isShiftDown())
                processor.getUndoManager().redo();
            else
                processor.getUndoManager().undo();
            bar.refreshState();
            return true;
        }
    }
    return false;
}

void GlitchKnightEditor::showAbout (bool shouldShow)
{
    about.setVisible (shouldShow);
    bar.setAboutOpen (shouldShow);
    if (shouldShow)
        about.toFront (true);
    else
        bar.toFront (false);
}

//==============================================================================
// Snapshot helpers used by gk_ui_snapshot.exe / validate_iter_4b.py
//==============================================================================
void GlitchKnightEditor::setMetersForSnapshot (float inDb, float outDb)
{
    processor.setMeterOverrideForSnapshot (inDb, outDb);
    bar.snapMetersForSnapshot (inDb, outDb);
}

void GlitchKnightEditor::snapAnimationsForSnapshot()
{
    if (orderSwitch != nullptr)
        orderSwitch->snapAnimationToTarget();
    if (instinct != nullptr)
        instinct->snapAnimationToTarget();
    if (engage != nullptr)
        engage->snapAnimationToTarget();
    if (siege != nullptr)
        siege->snapAnimationToTarget();
}

void GlitchKnightEditor::setAboutVisibleForSnapshot (bool visible)
{
    showAbout (visible);
}

void GlitchKnightEditor::setAbShowingBForSnapshot (bool showingB)
{
    processor.setShowingBForSnapshot (showingB);
    bar.refreshState();
}

void GlitchKnightEditor::setSiegePressedForSnapshot (bool pressed)
{
    if (siege != nullptr)
        siege->setPressedForSnapshot (pressed);
}

void GlitchKnightEditor::setForceReadoutsForSnapshot (bool shouldShow)
{
    for (auto* k : knobs)
        k->setForceReadoutForSnapshot (shouldShow);
}

void GlitchKnightEditor::setPresetForSnapshot (int index)
{
    processor.getPresets().loadPreset (index);
    bar.refreshState();
}

void GlitchKnightEditor::setOrderForSnapshot (int apvtsIndex)
{
    if (auto* p = processor.getApvts().getParameter ("CORE_ORDER"))
        p->setValueNotifyingHost (p->convertTo0to1 ((float) juce::jlimit (0, 4, apvtsIndex)));
    if (orderSwitch != nullptr)
        orderSwitch->snapAnimationToTarget();
    bar.refreshState();
}

void GlitchKnightEditor::setKnobNormForSnapshot (const juce::String& paramId, float norm)
{
    if (auto* p = processor.getApvts().getParameter (paramId))
        p->setValueNotifyingHost (juce::jlimit (0.0f, 1.0f, norm));
}

void GlitchKnightEditor::setInstinctForSnapshot (int index)
{
    if (auto* p = processor.getApvts().getParameter ("CORE_INSTINCT"))
        p->setValueNotifyingHost (p->convertTo0to1 ((float) juce::jlimit (0, 2, index)));
    if (instinct != nullptr)
        instinct->snapAnimationToTarget();
}

void GlitchKnightEditor::setInstinctAnimationForSnapshot (float pos)
{
    if (instinct != nullptr)
        instinct->setAnimationProgressForSnapshot (pos);
}

void GlitchKnightEditor::setInstinctLeverHiddenForSnapshot (bool hidden)
{
    if (instinct != nullptr)
        instinct->setLeverHiddenForSnapshot (hidden);
}

bool GlitchKnightEditor::saveInstinctProbe (const juce::File& file,
                                            float scaleFactor)
{
    if (instinct == nullptr)
        return false;

    const int side = instinct->getHeight();
    if (side <= 0)
        return false;

    auto img = instinct->createComponentSnapshot (
        juce::Rectangle<int> (0, 0, side, side), true, scaleFactor);
    if (! img.isValid())
        return false;

    file.deleteFile();
    std::unique_ptr<juce::FileOutputStream> stream (file.createOutputStream());
    if (stream == nullptr)
        return false;
    juce::PNGImageFormat png;
    return png.writeImageToStream (img, *stream);
}

void GlitchKnightEditor::setEngagePressedForSnapshot (bool pressed)
{
    if (engage != nullptr)
        engage->setPressedForSnapshot (pressed);
}

void GlitchKnightEditor::setLogoHoverForSnapshot (bool hovered)
{
    bar.setLogoHoverForSnapshot (hovered);
}

bool GlitchKnightEditor::saveControlProbe (const juce::File& file,
                                           const juce::String& controlId,
                                           float scaleFactor)
{
    juce::Component* target = nullptr;
    if (controlId == "CORE_ORDER")
        target = orderSwitch.get();
    else
    {
        static const char* ids[5] = { "CORE_WRATH", "CORE_DISCORD", "CORE_CLEAVE",
                                      "CORE_DECAY", "CORE_PURGE" };
        for (int i = 0; i < 5; ++i)
            if (controlId == ids[i] && i < knobs.size())
                target = knobs[i];
    }
    if (target == nullptr)
        return false;

    auto img = target->createComponentSnapshot (target->getLocalBounds(), true, scaleFactor);
    if (! img.isValid())
        return false;
    file.deleteFile();
    std::unique_ptr<juce::FileOutputStream> stream (file.createOutputStream());
    if (stream == nullptr)
        return false;
    juce::PNGImageFormat png;
    return png.writeImageToStream (img, *stream);
}

void GlitchKnightEditor::setPresetDirtyForSnapshot (bool dirty)
{
    if (dirty)
        processor.markPresetDirty();
    else
        processor.markPresetClean();
    bar.refreshState();
}

void GlitchKnightEditor::setPresetTextOverrideForSnapshot (const juce::String& text)
{
    bar.setPresetTextOverrideForSnapshot (text);
}

void GlitchKnightEditor::setCopyFlashForSnapshot (float progress, bool toB)
{
    bar.setCopyFlashForSnapshot (progress, toB);
}

void GlitchKnightEditor::setMixReadoutForSnapshot (bool on)
{
    bar.setMixReadoutForSnapshot (on);
    repaint();
}

void GlitchKnightEditor::stepOrderForSnapshot (int delta)
{
    if (orderSwitch != nullptr)
    {
        orderSwitch->stepPositionBy (delta);
        orderSwitch->snapAnimationToTarget();
    }
    bar.refreshState();
}

void GlitchKnightEditor::setAdvancedOpenForSnapshot (bool open)
{
    advanced->setOpenImmediate (open);
    bar.setAdvancedOpen (open);
    spotlight->setVisible (open);
    if (open)
    {
        spotlight->setActiveTab (advanced->getActiveTab());
        advanced->toFront (false);
        spotlight->toFront (false);
        advanced->toFront (false);
    }
    repaint();
}

void GlitchKnightEditor::setAdvancedTabForSnapshot (int tab)
{
    advanced->setActiveTab (juce::jlimit (0, 4, tab));
    spotlight->setActiveTab (advanced->getActiveTab());
    advanced->refreshFromState();
    repaint();
}

void GlitchKnightEditor::setAdvancedLinkForSnapshot (bool linked)
{
    if (auto* p = processor.getApvts().getParameter ("ADV_PURGE_LINK"))
        p->setValueNotifyingHost (linked ? 1.0f : 0.0f);
    processor.getApvts().copyState();
    advanced->refreshFromState();
    repaint();
}

void GlitchKnightEditor::setAdvancedTelemetryForSnapshot (float strike, float tail, float env)
{
    processor.getEngine().setTelemetryForSnapshot (strike, tail, env);
    advanced->refreshFromState();
}

bool GlitchKnightEditor::saveAdvScrollProbe (const juce::File& file, float scaleFactor)
{
    auto* scroll = advanced->getScroll();
    if (scroll == nullptr)
        return false;
    auto img = scroll->createComponentSnapshot (scroll->getLocalBounds(), true, scaleFactor);
    if (! img.isValid())
        return false;
    file.deleteFile();
    std::unique_ptr<juce::FileOutputStream> stream (file.createOutputStream());
    if (stream == nullptr)
        return false;
    juce::PNGImageFormat png;
    return png.writeImageToStream (img, *stream);
}

bool GlitchKnightEditor::runPurgeAutoUnlinkTest()
{
    return advanced->runPurgeAutoUnlinkSelfTest();
}

bool GlitchKnightEditor::runCcLearnTest()
{
    auto& apvts = processor.getApvts();
    auto& router = processor.getMidiCcRouter();
    auto& um = processor.getUndoManager();

    router.clearAll();
    if (auto* p = apvts.getParameter ("CORE_WRATH"))
        p->setValueNotifyingHost (0.5f);
    um.clearUndoHistory();

    const int paramIndex = router.getParamIndexForId ("CORE_WRATH");
    router.armLearnForId ("CORE_WRATH");

    juce::MidiBuffer midi;
    midi.addEvent (juce::MidiMessage::controllerEvent (1, 20, 100), 0);
    juce::AudioBuffer<float> buffer (2, 64);
    buffer.clear();
    processor.processBlock (buffer, midi);

    auto* wrath = apvts.getParameter ("CORE_WRATH");
    const bool learned = router.getParamForCc (20) == paramIndex
                      && router.getCcForParam (paramIndex) == 20
                      && std::abs (wrath->getValue() - 100.0f / 127.0f) < 0.01f;

    processor.getPresets().loadPreset (2);
    const bool survivedPreset = router.getParamForCc (20) == paramIndex;

    const bool pass = learned && survivedPreset;
    std::cout << "CC_LEARN_TEST learned=" << (learned ? "true" : "false")
              << " survived_preset=" << (survivedPreset ? "true" : "false")
              << " pass=" << (pass ? "true" : "false") << "\n";
    return pass;
}

bool GlitchKnightEditor::runOrderSnapTest (juce::String& summary)
{
    if (orderSwitch == nullptr)
        return false;

    bool ok = true;
    float maxErr = 0.0f;
    juce::String rows;
    for (int i = 0; i < 5; ++i)
    {
        setOrderForSnapshot (i);
        const float expected = LayoutData::instance().orderAngleDeg[i];
        float err = std::abs (orderSwitch->getCurrentAngle() - expected);
        if (err > 180.0f) err = std::abs (err - 360.0f);
        maxErr = juce::jmax (maxErr, err);
        if (err >= 1.6f || orderSwitch->isAnimating())
            ok = false;
        rows << " pos" << i << "=" << juce::String (orderSwitch->getCurrentAngle(), 2)
             << "/" << juce::String (expected, 2);
    }

    // Mechanical barriers: stepping far past either end must clamp.
    setOrderForSnapshot (4);
    const int hiBefore = orderSwitch->getIndex();
    orderSwitch->stepPositionBy (5);
    const int hiAfter = orderSwitch->getIndex();
    setOrderForSnapshot (3);
    const int loBefore = orderSwitch->getIndex();
    orderSwitch->stepPositionBy (-5);
    const int loAfter = orderSwitch->getIndex();
    const bool barriers = (hiBefore == hiAfter) && (loBefore == loAfter);
    ok = ok && barriers;

    summary = "ORDER_SNAP max_err_deg=" + juce::String (maxErr, 3)
            + " barriers=" + (barriers ? "true" : "false") + rows;
    return ok;
}

bool GlitchKnightEditor::runPresetsAudit (const juce::File& jsonFile)
{
    auto dump = processor.getPresets().exportFactoryPresets();
    if (auto* arr = dump.getArray())
    {
        for (int i = 0; i < arr->size(); ++i)
            processor.getPresets().loadPreset (i);
    }

    const bool autoUnlink = runPurgeAutoUnlinkTest();
    const int count = dump.getArray() != nullptr ? dump.getArray()->size() : 0;
    const bool pass = count == 14 && autoUnlink;

    juce::DynamicObject::Ptr obj (new juce::DynamicObject());
    obj->setProperty ("preset_count", count);
    obj->setProperty ("auto_unlink", autoUnlink);
    obj->setProperty ("pass", pass);
    obj->setProperty ("presets", dump);
    jsonFile.replaceWithText (juce::JSON::toString (juce::var (obj.get()), true));

    std::cout << "PRESETS_AUDIT count=" << count
              << " auto_unlink=" << (autoUnlink ? "true" : "false")
              << " pass=" << (pass ? "true" : "false") << "\n";
    return pass;
}

void GlitchKnightEditor::setPresetListOpenForSnapshot (bool open)
{
    presetPreview->setVisible (open);
    if (open)
    {
        presetPreview->setContent (processor.getPresets().getPresetNames(),
                                   processor.getPresets().getCurrentIndex(),
                                   designScale());
        resized();
        presetPreview->toFront (false);
    }
    repaint();
}
} // namespace gk
