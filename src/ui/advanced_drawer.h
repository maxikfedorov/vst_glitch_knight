#pragma once

#include <juce_gui_basics/juce_gui_basics.h>
#include <memory>
#include "advanced_layout.h"

namespace gk
{
class GlitchKnightProcessor;
class MidiCcRouter;
class AlchemicalScroll;
class AdvMiniKnob;
class AdvTogglePill;
class AdvDropdown;
class AdvNoteStepper;
class AdvSegmented;

/** Sliding Advanced drawer (5 tabs, 41 ADV params + SYS_MIDI_CHANNEL + CC map). */
class AdvancedDrawer : public juce::Component,
                       private juce::Timer
{
public:
    AdvancedDrawer (GlitchKnightProcessor&, MidiCcRouter&, const AdvancedLayout&);
    ~AdvancedDrawer() override;

    void paint (juce::Graphics&) override;
    void mouseDown (const juce::MouseEvent&) override;
    void resized() override;

    void setDesignScale (float s);
    void setBaseBounds (juce::Rectangle<int> r);

    void open (bool animate = true);
    void close (bool animate = true);
    void toggle();
    void setOpenImmediate (bool shouldOpen);
    bool isOpen() const noexcept { return targetOpen; }
    bool isFullyOpen() const noexcept { return progress >= 0.999f; }

    void setActiveTab (int index);
    int getActiveTab() const noexcept { return activeTab; }

    void refreshFromState();
    int getNumMappedCc() const;
    bool runPurgeAutoUnlinkSelfTest();

    AlchemicalScroll* getScroll() const noexcept { return scroll.get(); }
    std::function<void()> onOpenStateChanged;

private:
    void timerCallback() override;
    void applyBounds();
    void rebuildControls();
    void drawHeader (juce::Graphics&);
    void drawTabs (juce::Graphics&);
    void drawGroups (juce::Graphics&);
    void drawInfoCards (juce::Graphics&);
    void resetActiveTab();
    juce::Rectangle<float> localRect (const juce::Rectangle<float>& absRect) const;
    juce::Rectangle<float> designRect (const juce::Rectangle<float>& absRect) const;
    juce::Rectangle<float> clearAllButton() const;

    GlitchKnightProcessor& processor;
    MidiCcRouter& router;
    const AdvancedLayout& layout;

    juce::OwnedArray<juce::Component> controls;
    std::unique_ptr<AlchemicalScroll> scroll;
    juce::Rectangle<int> baseBounds;
    int activeTab = 0;
    float scale = 1.0f;
    float progress = 0.0f;
    float targetProgress = 0.0f;
    bool targetOpen = false;
    int lastRouterRevision = -1;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AdvancedDrawer)
};
} // namespace gk
