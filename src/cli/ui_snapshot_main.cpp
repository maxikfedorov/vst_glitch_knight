#include <juce_gui_basics/juce_gui_basics.h>
#include <juce_graphics/juce_graphics.h>
#include <iostream>

#include "plugin_editor.h"
#include "plugin_processor.h"
#include "preset_manager.h"

namespace
{
bool savePng (juce::Component& c, const juce::File& file)
{
    auto img = c.createComponentSnapshot (c.getLocalBounds(), true, 1.0f);
    if (! img.isValid() || img.getWidth() <= 0 || img.getHeight() <= 0)
        return false;

    file.deleteFile();
    std::unique_ptr<juce::FileOutputStream> stream (file.createOutputStream());
    if (stream == nullptr)
        return false;

    juce::PNGImageFormat png;
    return png.writeImageToStream (img, *stream);
}

void setParam (gk::GlitchKnightProcessor& p, const juce::String& id, float value)
{
    if (auto* param = p.getApvts().getParameter (id))
        param->setValueNotifyingHost (param->convertTo0to1 (value));
}

bool render (gk::GlitchKnightEditor& editor, const juce::File& file)
{
    if (! savePng (editor, file))
    {
        std::cerr << "failed to save " << file.getFullPathName() << "\n";
        return false;
    }
    std::cout << "saved " << file.getFullPathName()
              << " (" << editor.getWidth() << "x" << editor.getHeight() << ")\n";
    return true;
}
} // namespace

int main (int argc, char** argv)
{
    juce::ScopedJuceInitialiser_GUI init;

    auto outDir = juce::File::getCurrentWorkingDirectory().getChildFile (
        argc > 1 ? juce::String (argv[1]) : juce::String ("docs/reports/iter_4B_plots"));
    outDir.createDirectory();

    gk::GlitchKnightProcessor processor;
    processor.prepareToPlay (44100.0, 512);

    std::unique_ptr<juce::AudioProcessorEditor> base (processor.createEditor());
    auto* editor = dynamic_cast<gk::GlitchKnightEditor*> (base.get());
    if (editor == nullptr)
    {
        std::cerr << "failed to create GlitchKnightEditor\n";
        return 1;
    }

    // ---------------- 1. default: preset 01, ENGAGE ON, meters injected -----
    editor->setUiScale (1.0f);
    editor->setPresetForSnapshot (1);
    setParam (processor, "CORE_ENGAGE", 1.0f);
    setParam (processor, "CORE_SIEGE", 0.0f);
    setParam (processor, "CORE_ORDER", 0.0f);
    setParam (processor, "CORE_INSTINCT", 0.0f);
    processor.setMixLocked (false);
    editor->setAbShowingBForSnapshot (false);
    editor->setAboutVisibleForSnapshot (false);
    editor->setSiegePressedForSnapshot (false);
    editor->setMetersForSnapshot (-10.0f, -6.0f);
    editor->updateIndicatorsForSnapshot();
    editor->snapAnimationsForSnapshot();

    if (! render (*editor, outDir.getChildFile ("ui_4b_default_100.png")))
        return 2;

    // ---------------- 4. scale 85 % ---------------------------------------
    editor->setUiScale (0.85f);
    editor->snapAnimationsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4b_scale_85.png")))
        return 2;

    // ---------------- 5. scale 150 % --------------------------------------
    editor->setUiScale (1.50f);
    editor->snapAnimationsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4b_scale_150.png")))
        return 2;

    // ---------------- 2. active: SIEGE, ORDER IV, dirty *, B, mix lock ----
    editor->setUiScale (1.0f);
    setParam (processor, "CORE_ORDER", 3.0f);       // IV. FORGE -> -120.29 deg
    setParam (processor, "CORE_INSTINCT", 2.0f);    // STRIKE
    setParam (processor, "CORE_SIEGE", 1.0f);       // ruby LED on
    setParam (processor, "CORE_WRATH", 0.68f);      // makes the preset dirty
    editor->setPresetForSnapshot (1);
    setParam (processor, "CORE_WRATH", 0.68f);
    setParam (processor, "CORE_ORDER", 3.0f);
    setParam (processor, "CORE_INSTINCT", 2.0f);
    setParam (processor, "CORE_SIEGE", 1.0f);
    processor.setMixLocked (true);
    editor->setAbShowingBForSnapshot (true);
    editor->setSiegePressedForSnapshot (true);
    editor->setMetersForSnapshot (-7.5f, -4.0f);
    editor->setForceReadoutsForSnapshot (true);
    processor.markPresetDirty();
    editor->updateIndicatorsForSnapshot();
    editor->snapAnimationsForSnapshot();

    if (! render (*editor, outDir.getChildFile ("ui_4b_active_siege_100.png")))
        return 2;

    // ---------------- 3. About overlay ------------------------------------
    editor->setForceReadoutsForSnapshot (false);
    editor->setAboutVisibleForSnapshot (true);
    if (! render (*editor, outDir.getChildFile ("ui_4b_about_100.png")))
        return 2;
    editor->setAboutVisibleForSnapshot (false);

    return 0;
}
