#include "plugin_editor.h"
#include "plugin_processor.h"
#include "preset_manager.h"
#include "calibrated_knob.h"
#include "order_rotary_switch.h"
#include "toggle_switch_3way.h"
#include "footswitch_button.h"
#include "glow_led.h"
#include "ui_theme.h"
#include "ui_drawing.h"
#include "BinaryData.h"

namespace gk
{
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
    addChildComponent (about);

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
    setLookAndFeel (nullptr);
}

void GlitchKnightEditor::updateTooltipWindow()
{
    if (processor.areTooltipsEnabled())
    {
        if (tooltip == nullptr)
            tooltip = std::make_unique<juce::TooltipWindow> (this, 650);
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
            instinct->setBounds (juce::Rectangle<float> (side, side)
                                     .withCentre (spec.center * s).toNearestInt());
            instinct->setDesignScale (s);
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

    about.setBounds (getLocalBounds());

}

void GlitchKnightEditor::paint (juce::Graphics& g)
{
    g.fillAll (juce::Colour (0xff0b0a08));

    const float s = designScale();
    const auto full = getLocalBounds().toFloat();

    if (backdrop.isValid())
    {
        g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        g.drawImage (backdrop, full, juce::RectanglePlacement::stretchToFit);
    }

    if (bodyImage.isValid())
    {
        const auto dst = layout.bodyRect * s;
        // Soft contact shadow under the enclosure.
        draw::softShadow (g, dst.getCentre(), dst.getWidth() * 0.33f,
                          { 6.0f * s, 10.0f * s }, dst.getWidth() * 0.18f, 0.55f);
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
}

void GlitchKnightEditor::updateIndicatorsForSnapshot()
{
    updateIndicators();
    bar.refreshState();
}

bool GlitchKnightEditor::keyPressed (const juce::KeyPress& key)
{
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
} // namespace gk
