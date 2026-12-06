cmake_minimum_required(VERSION 3.22)
project(GlitchKnight VERSION 1.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(CMAKE_CROSSCOMPILING)
    include_directories(BEFORE "${CMAKE_CURRENT_SOURCE_DIR}/cmake/mingw-case-shim")
endif()

add_subdirectory(external/JUCE)

# ---------------------------------------------------------------------------
# 1. gk_dsp — pure DSP, no GUI/APVTS
# ---------------------------------------------------------------------------
add_library(gk_dsp STATIC
    src/dsp/glitch_knight_engine.cpp
    src/dsp/input_stage.cpp
    src/dsp/di_brain.cpp
    src/dsp/temporal_core.cpp
    src/dsp/amp_prep_stage.cpp
    src/dsp/pitch_shifter.cpp
    src/dsp/hilbert_freq_shifter.cpp
    src/dsp/comb_resonator.cpp
    src/dsp/bit_crusher.cpp
    src/dsp/harmonic_mutator.cpp
    src/dsp/stereo_spreader.cpp
    src/dsp/safety_limiter.cpp
)
set_target_properties(gk_dsp PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_include_directories(gk_dsp PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/src/dsp"
)
target_link_libraries(gk_dsp PUBLIC
    juce::juce_core
    juce::juce_audio_basics
    juce::juce_dsp
)
target_compile_features(gk_dsp PUBLIC cxx_std_20)
target_compile_definitions(gk_dsp PUBLIC
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
)

# ---------------------------------------------------------------------------
# 2. GlitchKnightAssets — embedded PNG + layout.json
# ---------------------------------------------------------------------------
juce_add_binary_data(GlitchKnightAssets
    SOURCES
        assets/backdrop_4x3.jpg
        assets/pedal_body.png
        assets/knob_white.png
        assets/knob_black.png
        assets/sw_base.png
        assets/sw_lever_up.png
        assets/sw_lever_center.png
        assets/sw_lever_down.png
        assets/fs_base.png
        assets/fs_button.png
        assets/icon_undo.png
        assets/icon_redo.png
        assets/layout.json
        assets/advanced_layout.json
        assets/EBGaramond12-Regular.ttf
        assets/EBGaramond12-Bold.ttf
        assets/UISans-Regular.ttf
        assets/UISans-Bold.ttf
        assets/icon_lock_closed.png
        assets/icon_lock_open.png
        assets/about_banner.jpg
        assets/scroll_1_input_brain.jpg
        assets/scroll_2_temporal_siege.jpg
        assets/scroll_3_order1_scream.jpg
        assets/scroll_3_order2_cyber.jpg
        assets/scroll_3_order3_shard.jpg
        assets/scroll_3_order4_forge.jpg
        assets/scroll_3_order5_veil.jpg
        assets/scroll_4_ampprep_purge.jpg
        assets/scroll_5_routing_midi.jpg
)
set_target_properties(GlitchKnightAssets PROPERTIES POSITION_INDEPENDENT_CODE ON)

# ---------------------------------------------------------------------------
# 3. gk_ui — AudioProcessor, Editor, ParameterLayout, snapshot
# ---------------------------------------------------------------------------
add_library(gk_ui STATIC
    src/processor/parameter_layout.cpp
    src/processor/plugin_processor.cpp
    src/processor/preset_manager.cpp
    src/processor/midi_cc_router.cpp
    src/processor/plugin_editor.cpp
    src/ui/ui_theme.cpp
    src/ui/ui_drawing.cpp
    src/ui/layout_data.cpp
    src/ui/sprite_mip_cache.cpp
    src/ui/medieval_look_and_feel.cpp
    src/ui/calibrated_knob.cpp
    src/ui/order_rotary_switch.cpp
    src/ui/toggle_switch_3way.cpp
    src/ui/footswitch_button.cpp
    src/ui/glow_led.cpp
    src/ui/top_system_bar.cpp
    src/ui/about_overlay.cpp
    src/ui/advanced_layout.cpp
    src/ui/adv_controls.cpp
    src/ui/spotlight_overlay.cpp
    src/ui/alchemical_scroll.cpp
    src/ui/advanced_drawer.cpp
)
set_target_properties(gk_ui PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_include_directories(gk_ui PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/src/dsp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/processor"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/ui"
)
target_link_libraries(gk_ui PUBLIC
    gk_dsp
    GlitchKnightAssets
    juce::juce_audio_processors
    juce::juce_gui_basics
    juce::juce_gui_extra
    juce::juce_data_structures
)

# ---------------------------------------------------------------------------
# 4. Plugin targets (Windows cross-build; also native when on Windows)
# ---------------------------------------------------------------------------
if(CMAKE_CROSSCOMPILING OR WIN32)
    juce_add_plugin(GlitchKnight
        FORMATS VST3 Standalone
        VERSION 1.1.0
        PRODUCT_NAME "Glitch Knight"
        COMPANY_NAME "FEDOROV"
        BUNDLE_ID "com.fedorov.glitchknight"
        PLUGIN_MANUFACTURER_CODE Fdor
        PLUGIN_CODE Gkni
        IS_SYNTH FALSE
        NEEDS_MIDI_INPUT TRUE
        NEEDS_MIDI_OUTPUT FALSE
        IS_MIDI_EFFECT FALSE
        EDITOR_WANTS_KEYBOARD_FOCUS FALSE
        COPY_PLUGIN_AFTER_BUILD FALSE
        VST3_CATEGORIES "Fx"
        VST3_AUTO_MANIFEST FALSE
    )

    target_link_libraries(GlitchKnight PRIVATE gk_ui juce::juce_audio_utils)
    target_compile_definitions(GlitchKnight PRIVATE
        JUCE_VST3_CAN_REPLACE_VST2=0
        JUCE_WEB_BROWSER=0
        JUCE_USE_CURL=0
    )

    if(CMAKE_CROSSCOMPILING)
        # Native Windows icon for the Standalone executable. The .ico path is
        # baked in as an absolute path because windres resolves relative paths
        # against the build directory, not the source tree.
        configure_file(
            "${CMAKE_CURRENT_SOURCE_DIR}/src/resources/glitch_knight_app.rc.in"
            "${CMAKE_CURRENT_BINARY_DIR}/glitch_knight_app.rc"
            @ONLY)
        target_sources(GlitchKnight_Standalone PRIVATE
            "${CMAKE_CURRENT_BINARY_DIR}/glitch_knight_app.rc")

        find_program(MINGW_STRIP x86_64-w64-mingw32-strip REQUIRED)
        add_custom_command(TARGET GlitchKnight_VST3 POST_BUILD
            COMMAND ${MINGW_STRIP} --strip-unneeded "$<TARGET_FILE:GlitchKnight_VST3>"
            COMMENT "Stripping GlitchKnight VST3")
        add_custom_command(TARGET GlitchKnight_Standalone POST_BUILD
            COMMAND ${MINGW_STRIP} --strip-unneeded "$<TARGET_FILE:GlitchKnight_Standalone>"
            COMMENT "Stripping GlitchKnight Standalone")
    endif()
endif()

# ---------------------------------------------------------------------------
# 5. Linux native validation tools
# ---------------------------------------------------------------------------
if(NOT CMAKE_CROSSCOMPILING)
    juce_add_console_app(gk_cli PRODUCT_NAME "gk_cli")
    target_sources(gk_cli PRIVATE src/cli/main.cpp)
    target_link_libraries(gk_cli PRIVATE
        gk_dsp
        juce::juce_audio_formats
        juce::juce_audio_basics
    )

    juce_add_console_app(gk_ui_snapshot PRODUCT_NAME "gk_ui_snapshot")
    target_sources(gk_ui_snapshot PRIVATE src/cli/ui_snapshot_main.cpp)
    target_link_libraries(gk_ui_snapshot PRIVATE
        gk_ui
    )
endif()
