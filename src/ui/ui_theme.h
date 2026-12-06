#pragma once

#include <juce_gui_basics/juce_gui_basics.h>
#include "BinaryData.h"

namespace gk::theme
{
/** Renaissance palette shared by every 4B component (matches layout.json). */
inline juce::Colour parchment()     { return juce::Colour (0xffe8dcc4); }
inline juce::Colour parchmentGold() { return juce::Colour (0xffe8d5aa); }
inline juce::Colour gold()          { return juce::Colour (0xffc9a24b); }
inline juce::Colour goldMuted()     { return juce::Colour (0xffb89858); }
inline juce::Colour cinnabar()      { return juce::Colour (0xffb8322a); }
inline juce::Colour obsidian()      { return juce::Colour (0xff171512); }
inline juce::Colour obsidianDark()  { return juce::Colour (0xff100e0c); }
inline juce::Colour barButton()     { return juce::Colour (0xff1e1b17); }
inline juce::Colour barOutline()    { return juce::Colour (0xff4e4029); }
inline juce::Colour activeFill()    { return juce::Colour (0xff2b1f13); }
inline juce::Colour activeText()    { return juce::Colour (0xfff0c76e); }
inline juce::Colour divider()       { return juce::Colour (0xff3a3020); }
inline juce::Colour steel()         { return juce::Colour (0xff6e7478); }
inline juce::Colour ledEngage()     { return juce::Colour (0xfff2b544); }
inline juce::Colour ledEngageCore() { return juce::Colour (0xfffff3c4); }
inline juce::Colour ledSiege()      { return juce::Colour (0xffe6422e); }
inline juce::Colour ledSiegeCore()  { return juce::Colour (0xffffc2b4); }

/** Embedded OFL faces; created once, thread-safe for the message thread. */
juce::Typeface::Ptr regularTypeface();
juce::Typeface::Ptr boldTypeface();

juce::Font bodyFont (float height);      // UI sans (small chrome)
juce::Font boldFont (float height);      // UI sans bold
juce::Font uiFont (float height);        // explicit UI sans regular
juce::Font uiBoldFont (float height);    // explicit UI sans bold
juce::Font displayFont (float height);   // EB Garamond Bold (logo/About title)

/** Decode a "#RRGGBB" string coming from layout.json. */
juce::Colour colourFromString (const juce::String& hex, juce::Colour fallback);
} // namespace gk::theme
