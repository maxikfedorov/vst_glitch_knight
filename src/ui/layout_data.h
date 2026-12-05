#pragma once

#include <juce_core/juce_core.h>
#include <juce_graphics/juce_graphics.h>
#include <vector>

namespace gk
{
/** Typed view over the embedded assets/layout.json contract.
    Every 4B coordinate comes from here; no magic numbers in the UI code.
*/
struct TopBarElement
{
    juce::String id, label;
    juce::Rectangle<float> rect;
    bool divider = false;
};

struct ControlSpec
{
    juce::String id, label, sprite, type;
    juce::Point<float> center;
    float visualDiameter = 0.0f;
    float spriteSize = 0.0f;
    float spriteFraction = 1.0f;
    float hitRadius = 0.0f;
    float recessRadius = 0.0f;
    float buttonToBaseRatio = 0.6304f;
    float buttonCover = 0.9f;
    std::vector<juce::String> positions;
    float ledX = 0.0f, ledY = 0.0f;
    bool hasLed = false;
};

struct LedSpec
{
    juce::String id;
    juce::Point<float> center;
    float rLens = 0.0f;
    float glowRadius = 0.0f;
    juce::Colour onColour, coreColour;
};

class LayoutData
{
public:
    static const LayoutData& instance();

    bool isValid() const noexcept { return loaded; }
    float canvasWidth() const noexcept  { return canvasW; }
    float canvasHeight() const noexcept { return canvasH; }
    juce::Rectangle<float> bodyRect;
    float topBarHeight = 48.0f;

    std::vector<TopBarElement> topBarElements;
    std::vector<ControlSpec> controls;
    std::vector<LedSpec> leds;

    /** Index 0..4 -> baked Roman numeral angle (12 o'clock = 0, CW positive). */
    float orderAngleDeg[5] = { -1.82f, -61.02f, 61.61f, -120.29f, 123.87f };

    const ControlSpec* find (const juce::String& id) const;
    const TopBarElement* findTopBar (const juce::String& id) const;

private:
    LayoutData();
    bool loaded = false;
    float canvasW = 960.0f, canvasH = 720.0f;
};
} // namespace gk
