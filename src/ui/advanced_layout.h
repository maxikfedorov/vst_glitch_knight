#pragma once

#include <juce_gui_basics/juce_gui_basics.h>

namespace gk
{
struct AdvControlSpec
{
    juce::String id, type, label, group;
    juce::String unit, title, body, onText, offText;
    juce::String dimParam;
    juce::String linkedSource;
    juce::Rectangle<float> bounds;
    juce::StringArray choices;
    float defaultValue = 0.0f;
    int decimals = 0;
    bool dimEquals = false;
    bool hasDim = false;
    bool isLinked = false;
};

struct AdvGroupSpec
{
    juce::String id, title;
    juce::Rectangle<float> bounds;
};

struct AdvTabSpec
{
    juce::String id, number, title, subtitle;
    juce::String scrollTitle, scrollCaption;
    juce::Array<AdvGroupSpec> groups;
    juce::Array<AdvControlSpec> controls;
    juce::StringArray spotlight;
};

/** Runtime view of assets/advanced_layout.json (embedded as binary data). */
class AdvancedLayout
{
public:
    AdvancedLayout();

    const juce::Array<AdvTabSpec>& getTabs() const noexcept { return tabs; }
    const AdvTabSpec& getTab (int index) const noexcept
    {
        return tabs.getReference (juce::jlimit (0, tabs.size() - 1, index));
    }
    int getNumTabs() const noexcept { return tabs.size(); }
    juce::Rectangle<float> getDrawerBounds() const noexcept { return drawer; }
    juce::Rectangle<float> getScrollBounds() const noexcept { return scrollBounds; }
    juce::Rectangle<float> getHeaderResetBounds() const noexcept { return headerReset; }
    juce::Rectangle<float> getHeaderCloseBounds() const noexcept { return headerClose; }
    juce::Rectangle<float> getLeftBounds() const noexcept { return left; }

    juce::Point<float> getTopKnobCentre (const juce::String& id) const noexcept;
    float getSpotlightHoleRadius() const noexcept { return holeRadius; }
    float getSpotlightTop() const noexcept { return spotlightTop; }
    float getSpotlightAlpha() const noexcept { return spotlightAlpha; }
    float getHeaderHeight() const noexcept { return headerHeight; }

    const AdvControlSpec* findControl (const juce::String& id) const noexcept;

private:
    void parse (const juce::var& root);

    juce::Array<AdvTabSpec> tabs;
    juce::HashMap<juce::String, juce::Point<float>> topKnobs;
    juce::Rectangle<float> drawer, scrollBounds, left, headerReset, headerClose;
    float holeRadius = 35.0f;
    float spotlightTop = 48.0f;
    float spotlightAlpha = 0.42f;
    float headerHeight = 34.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AdvancedLayout)
};
} // namespace gk
