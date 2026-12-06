#include "ui_theme.h"

namespace gk::theme
{
namespace
{
juce::Typeface::Ptr makeTypeface (const void* data, int size)
{
    return juce::Typeface::createSystemTypefaceFor (data, (size_t) size);
}

juce::Typeface::Ptr& regularSlot()
{
    static juce::Typeface::Ptr tf = makeTypeface (BinaryData::EBGaramond12Regular_ttf,
                                                  BinaryData::EBGaramond12Regular_ttfSize);
    return tf;
}

juce::Typeface::Ptr& boldSlot()
{
    static juce::Typeface::Ptr tf = makeTypeface (BinaryData::EBGaramond12Bold_ttf,
                                                  BinaryData::EBGaramond12Bold_ttfSize);
    return tf;
}

juce::Typeface::Ptr& uiRegularSlot()
{
    static juce::Typeface::Ptr tf = makeTypeface (BinaryData::UISansRegular_ttf,
                                                  BinaryData::UISansRegular_ttfSize);
    return tf;
}

juce::Typeface::Ptr& uiBoldSlot()
{
    static juce::Typeface::Ptr tf = makeTypeface (BinaryData::UISansBold_ttf,
                                                  BinaryData::UISansBold_ttfSize);
    return tf;
}
} // namespace

juce::Typeface::Ptr regularTypeface() { return regularSlot(); }
juce::Typeface::Ptr boldTypeface()    { return boldSlot(); }

// Small UI chrome uses the razor-sharp sans; Garamond is reserved for the
// logo and About headings (displayFont).
juce::Font bodyFont (float height)  { return juce::Font (uiRegularSlot()).withHeight (height); }
juce::Font boldFont (float height)  { return juce::Font (uiBoldSlot()).withHeight (height); }
juce::Font displayFont (float height)
{
    auto f = juce::Font (boldSlot()).withHeight (height);
    f.setHorizontalScale (1.06f);
    return f;
}

juce::Font uiFont (float height)     { return juce::Font (uiRegularSlot()).withHeight (height); }
juce::Font uiBoldFont (float height) { return juce::Font (uiBoldSlot()).withHeight (height); }

juce::Colour colourFromString (const juce::String& hex, juce::Colour fallback)
{
    // layout.json uses CSS-style "#RRGGBB". juce::Colour::fromString treats a
    // six-digit string as 0x00RRGGBB (alpha 0), so parse RGB explicitly.
    auto s = hex.trim();
    if (s.startsWithChar ('#'))
        s = s.substring (1);

    if (s.length() == 8)   // #AARRGGBB
        return juce::Colour::fromString ("0x" + s);
    if (s.length() == 6)
    {
        const auto v = s.getHexValue32();
        return juce::Colour::fromRGB ((juce::uint8) ((v >> 16) & 0xff),
                                      (juce::uint8) ((v >> 8) & 0xff),
                                      (juce::uint8) (v & 0xff));
    }
    if (s.length() == 3)   // #RGB
    {
        const auto v = s.getHexValue32();
        const auto r = (juce::uint8) (((v >> 8) & 0xf) * 17);
        const auto g = (juce::uint8) (((v >> 4) & 0xf) * 17);
        const auto b = (juce::uint8) ((v & 0xf) * 17);
        return juce::Colour::fromRGB (r, g, b);
    }
    return fallback;
}
} // namespace gk::theme
