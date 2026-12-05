#include <juce_gui_basics/juce_gui_basics.h>
#include <juce_graphics/juce_graphics.h>
#include <iostream>

#include "plugin_editor.h"
#include "plugin_processor.h"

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
} // namespace

int main (int argc, char** argv)
{
    juce::ScopedJuceInitialiser_GUI init;

    auto outDir = juce::File::getCurrentWorkingDirectory().getChildFile (
        argc > 1 ? juce::String (argv[1]) : juce::String ("docs/reports/iter_1B_plots"));
    outDir.createDirectory();

    gk::GlitchKnightProcessor processor;
    processor.prepareToPlay (44100.0, 512);

    std::unique_ptr<juce::AudioProcessorEditor> editor (processor.createEditor());
    if (editor == nullptr)
    {
        std::cerr << "failed to create editor\n";
        return 1;
    }

    struct Scale { float factor; const char* name; };
    const Scale scales[] = { { 1.00f, "ui_skeleton_100.png" },
                             { 1.25f, "ui_skeleton_125.png" },
                             { 1.50f, "ui_skeleton_150.png" } };

    for (const auto& s : scales)
    {
        if (auto* gkEditor = dynamic_cast<gk::GlitchKnightEditor*> (editor.get()))
            gkEditor->setUiScale (s.factor);

        const auto file = outDir.getChildFile (s.name);
        if (! savePng (*editor, file))
        {
            std::cerr << "failed to save " << file.getFullPathName() << "\n";
            return 2;
        }
        std::cout << "saved " << file.getFullPathName()
                  << " (" << editor->getWidth() << "x" << editor->getHeight() << ")\n";
    }

    return 0;
}
