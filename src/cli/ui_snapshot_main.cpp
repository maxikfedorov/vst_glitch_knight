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
        argc > 1 ? juce::String (argv[1]) : juce::String ("docs/reports/iter_4C_plots"));
    outDir.createDirectory();

    gk::GlitchKnightProcessor processor;
    processor.prepareToPlay (44100.0, 512);

    if (argc > 2 && juce::String (argv[2]) == "--cc-learn-test")
    {
        auto* editor = dynamic_cast<gk::GlitchKnightEditor*> (processor.createEditor());
        std::unique_ptr<juce::AudioProcessorEditor> holder (editor);
        if (editor == nullptr)
            return 1;
        const bool ok = editor->runCcLearnTest();
        return ok ? 0 : 5;
    }

    if (argc > 2 && juce::String (argv[2]) == "--undo-test")
    {
        auto& apvts = processor.getApvts();
        auto& um = processor.getUndoManager();
        auto* wrath = apvts.getParameter ("CORE_WRATH");
        um.clearUndoHistory();

        juce::ParameterAttachment attachment (*wrath, [] (float) {}, &um);
        const float start = wrath->convertFrom0to1 (wrath->getValue());

        attachment.beginGesture();
        attachment.setValueAsPartOfGesture (0.20f);
        attachment.endGesture();
        apvts.copyState();

        attachment.beginGesture();
        attachment.setValueAsPartOfGesture (0.80f);
        attachment.endGesture();
        apvts.copyState();

        um.undo();
        const float afterOne = wrath->convertFrom0to1 (wrath->getValue());
        um.undo();
        const float afterTwo = wrath->convertFrom0to1 (wrath->getValue());

        const bool pass = std::abs (afterOne - 0.20f) < 1e-3f
                          && std::abs (afterTwo - start) < 1e-3f;
        std::cout << "UNDO_TEST steps=" << 2
                  << " start=" << start
                  << " after_one=" << afterOne
                  << " after_two=" << afterTwo
                  << " pass=" << (pass ? "true" : "false") << "\n";
        return pass ? 0 : 3;
    }

    std::unique_ptr<juce::AudioProcessorEditor> base (processor.createEditor());
    auto* editor = dynamic_cast<gk::GlitchKnightEditor*> (base.get());
    if (editor == nullptr)
    {
        std::cerr << "failed to create GlitchKnightEditor\n";
        return 1;
    }

    if (argc > 2 && juce::String (argv[2]) == "--presets-audit")
    {
        const auto base = outDir.getFileName();
        const bool is7 = base.containsIgnoreCase ("7");
        const bool is6b = base.containsIgnoreCase ("6b");
        const bool is6a = base.containsIgnoreCase ("6a");
        const bool is5c = base.containsIgnoreCase ("5c");
        const bool ok = editor->runPresetsAudit (outDir.getChildFile (
            is7 ? "presets_7.json"
                : (is6b ? "presets_6b.json"
                        : (is6a ? "presets_6a.json"
                                : (is5c ? "presets_5c.json" : "presets_5b.json")))));
        return ok ? 0 : 4;
    }

    if (argc > 2 && juce::String (argv[2]) == "--order-snap-test")
    {
        juce::String summary;
        const bool ok = editor->runOrderSnapTest (summary);
        std::cout << summary << " pass=" << (ok ? "true" : "false") << "\n";
        return ok ? 0 : 7;
    }

    auto resetDefaultState = [&]
    {
        editor->setUiScale (1.0f);
        editor->setAdvancedOpenForSnapshot (false);
        editor->setAdvancedTabForSnapshot (0);
        editor->setAdvancedLinkForSnapshot (true);
        editor->setPresetListOpenForSnapshot (false);
        editor->setAboutVisibleForSnapshot (false);
        editor->setLogoHoverForSnapshot (false);
        editor->setForceReadoutsForSnapshot (false);
        editor->setPresetForSnapshot (1);
        setParam (processor, "CORE_ENGAGE", 1.0f);
        setParam (processor, "CORE_SIEGE", 0.0f);
        setParam (processor, "CORE_INSTINCT", 0.0f);
        setParam (processor, "CORE_ORDER", 0.0f);
        setParam (processor, "CORE_WRATH", 0.55f);
        processor.setMixLocked (false);
        editor->setAbShowingBForSnapshot (false);
        editor->setSiegePressedForSnapshot (false);
        editor->setEngagePressedForSnapshot (false);
        editor->setMetersForSnapshot (-10.0f, -6.0f);
        editor->snapAnimationsForSnapshot();
    };

    if (argc > 2 && juce::String (argv[2]) == "--toggle-strip")
    {
        resetDefaultState();
        editor->setForceReadoutsForSnapshot (false);
        editor->setMetersForSnapshot (-10.0f, -6.0f);

        const int positions[3] = { 0, 1, 2 };
        const char* posName[3] = { "constant", "tail", "strike" };
        for (int i = 0; i < 3; ++i)
        {
            editor->setInstinctForSnapshot (positions[i]);
            editor->updateIndicatorsForSnapshot();
            editor->snapAnimationsForSnapshot();
            if (! render (*editor, outDir.getChildFile (
                    juce::String ("toggle_strip_pos_") + posName[i] + "_100.png")))
                return 2;
            if (! editor->saveInstinctProbe (outDir.getChildFile (
                    juce::String ("toggle_zoom_pos_") + posName[i] + "_300.png"), 3.0f))
                return 2;
        }

        const float anims[5] = { -1.0f, -0.55f, 0.0f, 0.55f, 1.0f };
        const char* animName[5] = { "m1.00", "m0.55", "p0.00", "p0.55", "p1.00" };
        for (int i = 0; i < 5; ++i)
        {
            editor->setInstinctAnimationForSnapshot (anims[i]);
            editor->updateIndicatorsForSnapshot();
            if (! render (*editor, outDir.getChildFile (
                    juce::String ("toggle_strip_anim_") + animName[i] + "_100.png")))
                return 2;
            if (! editor->saveInstinctProbe (outDir.getChildFile (
                    juce::String ("toggle_zoom_anim_") + animName[i] + "_300.png"), 3.0f))
                return 2;
        }

        // Base-only reference for the numeric motion / brightness audit.
        const float baseframes[3] = { -1.0f, 0.0f, 1.0f };
        const char* baseName[3] = { "m1.00", "p0.00", "p1.00" };
        for (int i = 0; i < 3; ++i)
        {
            editor->setInstinctAnimationForSnapshot (baseframes[i]);
            editor->setInstinctLeverHiddenForSnapshot (true);
            if (! editor->saveInstinctProbe (outDir.getChildFile (
                    juce::String ("toggle_zoom_baseonly_") + baseName[i] + "_300.png"), 3.0f))
                return 2;
            editor->setInstinctLeverHiddenForSnapshot (false);
        }
        editor->setInstinctAnimationForSnapshot (0.0f);
        editor->setInstinctLeverHiddenForSnapshot (true);
        if (! editor->saveInstinctProbe (
                outDir.getChildFile ("toggle_zoom_baseonly_300.png"), 3.0f))
            return 2;
        editor->setInstinctLeverHiddenForSnapshot (false);
        editor->setInstinctForSnapshot (1);
        return 0;
    }

    if (argc > 2 && juce::String (argv[2]) == "--toggle-first-frame")
    {
        // A brand-new editor per UI scale: the first probe below is literally
        // the first paint, before any timer/indicator update can warm a cache.
        const float scales[5] = { 0.85f, 1.0f, 1.15f, 1.25f, 1.5f };
        const float physicists[4] = { 1.0f, 1.25f, 1.5f, 2.0f };
        for (const float s : scales)
        {
            std::unique_ptr<juce::AudioProcessorEditor> fresh (processor.createEditor());
            auto* freshEditor = dynamic_cast<gk::GlitchKnightEditor*> (fresh.get());
            if (freshEditor == nullptr)
                return 1;
            freshEditor->setUiScale (s);
            for (const float p : physicists)
            {
                const juce::String tag = "toggle_ff_s"
                    + juce::String (juce::roundToInt (s * 100.0f)).paddedLeft ('0', 3)
                    + "_p"
                    + juce::String (juce::roundToInt (p * 100.0f)).paddedLeft ('0', 3)
                    + ".png";
                if (! freshEditor->saveInstinctProbe (outDir.getChildFile (tag), p))
                    return 2;
            }
        }
        return 0;
    }

    if (argc > 2 && juce::String (argv[2]) == "--iter-5b")
    {
        resetDefaultState();
        editor->setForceReadoutsForSnapshot (false);
        editor->updateIndicatorsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_5b_closed_100.png")))
            return 2;

        editor->setForceReadoutsForSnapshot (true);
        editor->setAdvancedTelemetryForSnapshot (0.85f, 0.55f, 0.62f);
        for (int tab = 0; tab < 5; ++tab)
        {
            editor->setAdvancedOpenForSnapshot (true);
            editor->setAdvancedTabForSnapshot (tab);
            editor->updateIndicatorsForSnapshot();
            editor->snapAnimationsForSnapshot();
            if (! render (*editor, outDir.getChildFile (
                    "ui_5b_tab" + juce::String (tab + 1) + "_"
                    + juce::StringArray { "input", "temporal", "mutator", "ampprep", "routing" }[tab]
                    + "_100.png")))
                return 2;
        }

        // Scroll III: five ORDER states, each a full tab snapshot + a probe.
        editor->setAdvancedTabForSnapshot (2);
        for (int order = 0; order < 5; ++order)
        {
            editor->setOrderForSnapshot (order);
            editor->setAdvancedTelemetryForSnapshot (0.4f + 0.1f * (float) order, 0.5f, 0.7f);
            if (! render (*editor, outDir.getChildFile (
                    "ui_5b_tab3_order_" + juce::String (order) + ".png")))
                return 2;
            if (! editor->saveAdvScrollProbe (outDir.getChildFile (
                    "probe_scroll3_order_" + juce::String (order) + ".png"), 2.0f))
                return 2;
        }
        editor->setOrderForSnapshot (0);

        // AMP-PREP unlinked state.
        editor->setAdvancedTabForSnapshot (3);
        editor->setAdvancedLinkForSnapshot (false);
        editor->setAdvancedTelemetryForSnapshot (0.75f, 0.4f, 0.5f);
        if (! render (*editor, outDir.getChildFile ("ui_5b_tab4_unlinked_100.png")))
            return 2;
        editor->setAdvancedLinkForSnapshot (true);

        // 150 % drawer scaling.
        editor->setUiScale (1.5f);
        editor->setAdvancedTabForSnapshot (1);
        editor->setAdvancedOpenForSnapshot (true);
        editor->updateIndicatorsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_5b_tab2_scale_150.png")))
            return 2;
        editor->setUiScale (1.0f);
        editor->setAdvancedOpenForSnapshot (false);
        return 0;
    }

    if (argc > 2 && juce::String (argv[2]) == "--iter-5c")
    {
        resetDefaultState();
        editor->setForceReadoutsForSnapshot (false);
        editor->updateIndicatorsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_5c_closed_100.png")))
            return 2;

        editor->setForceReadoutsForSnapshot (true);
        editor->setAdvancedTelemetryForSnapshot (0.85f, 0.55f, 0.62f);
        for (int tab = 0; tab < 5; ++tab)
        {
            editor->setAdvancedOpenForSnapshot (true);
            editor->setAdvancedTabForSnapshot (tab);
            editor->updateIndicatorsForSnapshot();
            editor->snapAnimationsForSnapshot();
            if (! render (*editor, outDir.getChildFile (
                    "ui_5c_tab" + juce::String (tab + 1) + "_"
                    + juce::StringArray { "input", "temporal", "mutator", "ampprep", "routing" }[tab]
                    + "_100.png")))
                return 2;
        }

        // Scroll III: five ORDER states, each a full tab snapshot + a probe.
        editor->setAdvancedTabForSnapshot (2);
        for (int order = 0; order < 5; ++order)
        {
            editor->setOrderForSnapshot (order);
            editor->setAdvancedTelemetryForSnapshot (0.4f + 0.1f * (float) order, 0.5f, 0.7f);
            if (! render (*editor, outDir.getChildFile (
                    "ui_5c_tab3_order_" + juce::String (order) + ".png")))
                return 2;
            if (! editor->saveAdvScrollProbe (outDir.getChildFile (
                    "probe_scroll3_order_" + juce::String (order) + ".png"), 2.0f))
                return 2;
        }
        editor->setOrderForSnapshot (0);

        // AMP-PREP unlinked / dimmed state.
        editor->setAdvancedTabForSnapshot (3);
        editor->setAdvancedLinkForSnapshot (false);
        editor->setAdvancedTelemetryForSnapshot (0.75f, 0.4f, 0.5f);
        if (! render (*editor, outDir.getChildFile ("ui_5c_tab4_unlinked_100.png")))
            return 2;
        editor->setAdvancedLinkForSnapshot (true);

        // 150 % drawer scaling.
        editor->setUiScale (1.5f);
        editor->setAdvancedTabForSnapshot (1);
        editor->setAdvancedOpenForSnapshot (true);
        editor->updateIndicatorsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_5c_tab2_scale_150.png")))
            return 2;
        editor->setUiScale (1.0f);
        editor->setAdvancedOpenForSnapshot (false);
        return 0;
    }

    if (argc > 2 && juce::String (argv[2]) == "--iter-7")
    {
        resetDefaultState();
        editor->setUiScale (1.0f);
        editor->setForceReadoutsForSnapshot (true);
        editor->setAdvancedTelemetryForSnapshot (0.85f, 0.55f, 0.62f);

        // Nine live scroll states: five tabs + five MUTATOR Orders.
        for (int tab = 0; tab < 5; ++tab)
        {
            editor->setAdvancedOpenForSnapshot (true);
            editor->setAdvancedTabForSnapshot (tab);
            editor->setAdvancedLinkForSnapshot (true);
            editor->updateIndicatorsForSnapshot();
            editor->snapAnimationsForSnapshot();
            if (! render (*editor, outDir.getChildFile (
                    "ui_7_tab" + juce::String (tab + 1) + "_"
                    + juce::StringArray { "input", "temporal", "mutator", "ampprep", "routing" }[tab]
                    + "_100.png")))
                return 2;
        }

        editor->setAdvancedTabForSnapshot (2);
        for (int order = 0; order < 5; ++order)
        {
            editor->setOrderForSnapshot (order);
            editor->setAdvancedTelemetryForSnapshot (0.4f + 0.1f * (float) order, 0.5f, 0.7f);
            editor->updateIndicatorsForSnapshot();
            editor->snapAnimationsForSnapshot();
            if (! render (*editor, outDir.getChildFile (
                    "ui_7_tab3_order" + juce::String (order) + "_100.png")))
                return 2;
        }
        editor->setOrderForSnapshot (0);

        // 150 % release captures for README / collage.
        editor->setUiScale (1.5f);
        editor->setAdvancedOpenForSnapshot (false);
        editor->setForceReadoutsForSnapshot (false);
        editor->updateIndicatorsForSnapshot();
        editor->snapAnimationsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_7_front_150.png")))
            return 2;

        editor->setForceReadoutsForSnapshot (true);
        editor->setAdvancedTelemetryForSnapshot (0.85f, 0.55f, 0.62f);
        for (const int tab : { 0, 2, 3 })
        {
            editor->setAdvancedOpenForSnapshot (true);
            editor->setAdvancedTabForSnapshot (tab);
            editor->setAdvancedTelemetryForSnapshot (0.85f, 0.55f, 0.62f);
            editor->updateIndicatorsForSnapshot();
            editor->snapAnimationsForSnapshot();
            const juce::String name = tab == 0 ? "ui_7_tab1_input_150.png"
                                    : tab == 2 ? "ui_7_tab3_scream_150.png"
                                               : "ui_7_tab4_ampprep_150.png";
            if (! render (*editor, outDir.getChildFile (name)))
                return 2;
        }

        editor->setUiScale (1.0f);
        editor->setAdvancedOpenForSnapshot (false);
        editor->setAboutVisibleForSnapshot (true);
        editor->updateIndicatorsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_7_about_100.png")))
            return 2;
        editor->setAboutVisibleForSnapshot (false);
        return 0;
    }

    if (argc > 2 && juce::String (argv[2]) == "--iter-6b")
    {
        // Release showcase captures at the native 150 % editor size
        // (1440 x 1080), plus an About overlay probe at 100 %.
        resetDefaultState();

        editor->setUiScale (1.5f);
        editor->setForceReadoutsForSnapshot (false);
        editor->updateIndicatorsForSnapshot();
        editor->snapAnimationsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_6b_front_150.png")))
            return 2;

        editor->setForceReadoutsForSnapshot (true);
        editor->setAdvancedTelemetryForSnapshot (0.85f, 0.55f, 0.62f);

        // III. MUTATOR - spotlight cut-outs + SCROLL III (SCREAM sigil).
        editor->setAdvancedOpenForSnapshot (true);
        editor->setAdvancedTabForSnapshot (2);
        editor->setAdvancedLinkForSnapshot (true);
        editor->updateIndicatorsForSnapshot();
        editor->snapAnimationsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_6b_mutator_150.png")))
            return 2;

        // IV. AMP-PREP - spotlight on PURGE + SCROLL IV (PURGE LINK ACTIVE).
        editor->setAdvancedTabForSnapshot (3);
        editor->setAdvancedTelemetryForSnapshot (0.75f, 0.4f, 0.5f);
        editor->updateIndicatorsForSnapshot();
        editor->snapAnimationsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_6b_ampprep_150.png")))
            return 2;

        // About overlay at 100 %: confirms the v1.0.0 build string.
        editor->setUiScale (1.0f);
        editor->setAdvancedOpenForSnapshot (false);
        editor->setAboutVisibleForSnapshot (true);
        editor->updateIndicatorsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_6b_about_100.png")))
            return 2;
        editor->setAboutVisibleForSnapshot (false);
        return 0;
    }

    if (argc > 2 && juce::String (argv[2]) == "--iter-6a")
    {
        resetDefaultState();
        editor->setForceReadoutsForSnapshot (false);
        editor->updateIndicatorsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_6a_closed_100.png")))
            return 2;

        editor->setMixReadoutForSnapshot (true);
        if (! render (*editor, outDir.getChildFile ("ui_6a_topbar_mix_100.png")))
            return 2;
        editor->setMixReadoutForSnapshot (false);

        editor->setCopyFlashForSnapshot (0.25f, true);
        if (! render (*editor, outDir.getChildFile ("ui_6a_copy_flash_ab_100.png")))
            return 2;
        editor->setCopyFlashForSnapshot (0.25f, false);
        if (! render (*editor, outDir.getChildFile ("ui_6a_copy_flash_ba_100.png")))
            return 2;
        editor->setCopyFlashForSnapshot (0.0f, true);

        editor->setForceReadoutsForSnapshot (true);
        editor->setAdvancedTelemetryForSnapshot (0.85f, 0.55f, 0.62f);
        for (int tab = 0; tab < 5; ++tab)
        {
            editor->setAdvancedOpenForSnapshot (true);
            editor->setAdvancedTabForSnapshot (tab);
            editor->updateIndicatorsForSnapshot();
            editor->snapAnimationsForSnapshot();
            if (! render (*editor, outDir.getChildFile (
                    "ui_6a_tab" + juce::String (tab + 1) + "_"
                    + juce::StringArray { "input", "temporal", "mutator", "ampprep", "routing" }[tab]
                    + "_100.png")))
                return 2;
        }

        // Scroll III: five ORDER states, each a full tab snapshot + a probe.
        editor->setAdvancedTabForSnapshot (2);
        for (int order = 0; order < 5; ++order)
        {
            editor->setOrderForSnapshot (order);
            editor->setAdvancedTelemetryForSnapshot (0.4f + 0.1f * (float) order, 0.5f, 0.7f);
            if (! render (*editor, outDir.getChildFile (
                    "ui_6a_tab3_order_" + juce::String (order) + ".png")))
                return 2;
            if (! editor->saveAdvScrollProbe (outDir.getChildFile (
                    "probe_scroll3_order_" + juce::String (order) + ".png"), 2.0f))
                return 2;
        }
        editor->setOrderForSnapshot (0);

        // AMP-PREP unlinked / dimmed state.
        editor->setAdvancedTabForSnapshot (3);
        editor->setAdvancedLinkForSnapshot (false);
        editor->setAdvancedTelemetryForSnapshot (0.75f, 0.4f, 0.5f);
        if (! render (*editor, outDir.getChildFile ("ui_6a_tab4_unlinked_100.png")))
            return 2;
        editor->setAdvancedLinkForSnapshot (true);

        // 150 % drawer scaling.
        editor->setUiScale (1.5f);
        editor->setAdvancedTabForSnapshot (1);
        editor->setAdvancedOpenForSnapshot (true);
        editor->updateIndicatorsForSnapshot();
        if (! render (*editor, outDir.getChildFile ("ui_6a_tab2_scale_150.png")))
            return 2;
        editor->setUiScale (1.0f);
        editor->setAdvancedOpenForSnapshot (false);
        return 0;
    }

    // ---------------- default 100 % --------------------------------------
    resetDefaultState();
    editor->updateIndicatorsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_default_100.png")))
        return 2;

    // ---------------- ORDER: all five APVTS positions ---------------------
    for (int i = 0; i < 5; ++i)
    {
        editor->setOrderForSnapshot (i);
        if (! render (*editor, outDir.getChildFile ("ui_4c_order_" + juce::String (i) + ".png")))
            return 2;
        if (! editor->saveControlProbe (outDir.getChildFile ("probe_order_" + juce::String (i) + ".png"),
                                       "CORE_ORDER", 6.0f))
            return 2;
    }
    // ORDER barriers: stepping past the ends must not wrap 360 degrees.
    editor->setOrderForSnapshot (3);
    editor->stepOrderForSnapshot (-5);
    if (! render (*editor, outDir.getChildFile ("ui_4c_order_barrier_lo.png")))
        return 2;
    if (! editor->saveControlProbe (outDir.getChildFile ("probe_order_barrier_lo.png"),
                                   "CORE_ORDER", 6.0f))
        return 2;
    editor->setOrderForSnapshot (4);
    editor->stepOrderForSnapshot (5);
    if (! render (*editor, outDir.getChildFile ("ui_4c_order_barrier_hi.png")))
        return 2;
    if (! editor->saveControlProbe (outDir.getChildFile ("probe_order_barrier_hi.png"),
                                   "CORE_ORDER", 6.0f))
        return 2;
    editor->setOrderForSnapshot (0);

    // ---------------- white knob: 0.0 / 0.5 / 1.0 -------------------------
    for (const float norm : { 0.0f, 0.5f, 1.0f })
    {
        editor->setKnobNormForSnapshot ("CORE_WRATH", norm);
        editor->snapAnimationsForSnapshot();
        const int pct = juce::roundToInt (norm * 100.0f);
        if (! render (*editor, outDir.getChildFile ("ui_4c_knob_" + juce::String (pct) + ".png")))
            return 2;
        if (! editor->saveControlProbe (outDir.getChildFile ("probe_knob_" + juce::String (pct) + ".png"),
                                       "CORE_WRATH", 6.0f))
            return 2;
    }
    editor->setKnobNormForSnapshot ("CORE_WRATH", 0.55f);

    // ---------------- footswitch RELEASED / PRESSED -----------------------
    setParam (processor, "CORE_SIEGE", 0.0f);
    editor->setSiegePressedForSnapshot (false);
    editor->snapAnimationsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_footswitch_released.png")))
        return 2;

    editor->setSiegePressedForSnapshot (true);
    editor->snapAnimationsForSnapshot();
    editor->updateIndicatorsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_footswitch_pressed.png")))
        return 2;
    editor->setSiegePressedForSnapshot (false);

    // ---------------- active state (ORDER IV, SIEGE, B, lock) -------------
    resetDefaultState();
    editor->setOrderForSnapshot (3);
    editor->setInstinctForSnapshot (2);
    setParam (processor, "CORE_SIEGE", 1.0f);
    processor.setMixLocked (true);
    editor->setAbShowingBForSnapshot (true);
    editor->setSiegePressedForSnapshot (true);
    editor->setMetersForSnapshot (-6.0f, -2.0f);
    editor->updateIndicatorsForSnapshot();
    editor->snapAnimationsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_active_100.png")))
        return 2;
    editor->setSiegePressedForSnapshot (false);

    // ---------------- A>B copy direction: A active and B active -----------
    resetDefaultState();
    editor->setAbShowingBForSnapshot (false);
    editor->updateIndicatorsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_ab_a.png")))
        return 2;
    editor->setAbShowingBForSnapshot (true);
    editor->updateIndicatorsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_ab_b.png")))
        return 2;

    // ---------------- preset elision + dirty star -------------------------
    resetDefaultState();
    editor->setPresetTextOverrideForSnapshot (juce::String::fromUTF8 ("03  \xc2\xb7  III. SHARD \xe2\x80\x94 Raptio Kinetic Breakdown (Live Version)"));
    editor->setPresetDirtyForSnapshot (true);
    editor->updateIndicatorsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_preset_elide.png")))
        return 2;
    editor->setPresetTextOverrideForSnapshot ({});
    editor->setPresetDirtyForSnapshot (false);

    // ---------------- A->B copy flash animation ---------------------------
    resetDefaultState();
    editor->setCopyFlashForSnapshot (0.25f, true);
    editor->updateIndicatorsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_copy_flash_ab.png")))
        return 2;
    editor->setCopyFlashForSnapshot (0.25f, false);
    if (! render (*editor, outDir.getChildFile ("ui_4c_copy_flash_ba.png")))
        return 2;
    editor->setCopyFlashForSnapshot (0.0f, true);

    // ---------------- top bar: logo hover + preset list open --------------
    resetDefaultState();
    editor->setLogoHoverForSnapshot (true);
    editor->setPresetListOpenForSnapshot (true);
    editor->updateIndicatorsForSnapshot();
    if (! render (*editor, outDir.getChildFile ("ui_4c_topbar_open_100.png")))
        return 2;
    editor->setPresetListOpenForSnapshot (false);
    editor->setLogoHoverForSnapshot (false);

    // ---------------- About overlay ---------------------------------------
    editor->setAboutVisibleForSnapshot (true);
    if (! render (*editor, outDir.getChildFile ("ui_4c_about_100.png")))
        return 2;
    editor->setAboutVisibleForSnapshot (false);

    // ---------------- discrete scale 85 / 150 -----------------------------
    editor->setUiScale (0.85f);
    if (! render (*editor, outDir.getChildFile ("ui_4c_scale_85.png")))
        return 2;
    editor->setUiScale (1.50f);
    if (! render (*editor, outDir.getChildFile ("ui_4c_scale_150.png")))
        return 2;

    return 0;
}
