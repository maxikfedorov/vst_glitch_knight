#include "layout_data.h"
#include "BinaryData.h"
#include "ui_theme.h"

namespace gk
{
namespace
{
juce::var child (const juce::var& v, const char* name)
{
    if (auto* obj = v.getDynamicObject())
        return obj->getProperty (name);
    return {};
}

juce::Rectangle<float> rectFrom (const juce::var& v)
{
    return { (float) (double) child (v, "x"), (float) (double) child (v, "y"),
             (float) (double) child (v, "w"), (float) (double) child (v, "h") };
}

float num (const juce::var& v, const char* name, float fallback = 0.0f)
{
    const auto p = child (v, name);
    return p.isVoid() ? fallback : (float) (double) p;
}

juce::String str (const juce::var& v, const char* name)
{
    return child (v, name).toString();
}

float arrayNum (const juce::var& v, int index, float fallback = 0.0f)
{
    if (auto* a = v.getArray())
        if (index < a->size())
            return (float) (double) (*a)[index];
    return fallback;
}
} // namespace

LayoutData::LayoutData()
{
    auto text = juce::String::fromUTF8 (BinaryData::layout_json,
                                        (int) BinaryData::layout_jsonSize);
    juce::var root;
    const auto parseResult = juce::JSON::parse (text, root);
    if (parseResult.failed() || ! root.isObject())
        return;

    if (auto* c = child (root, "canvas").getArray())
        if (c->size() >= 2)
        {
            canvasW = (float) (double) (*c)[0];
            canvasH = (float) (double) (*c)[1];
        }

    const auto body = child (root, "body");
    const auto bodyRectVar = child (body, "canvas_rect");
    bodyRect = juce::Rectangle<float> (arrayNum (bodyRectVar, 0),
                                       arrayNum (bodyRectVar, 1),
                                       arrayNum (bodyRectVar, 2),
                                       arrayNum (bodyRectVar, 3));

    const auto bar = child (root, "top_bar");
    topBarHeight = num (bar, "height", 48.0f);
    if (auto* elems = child (bar, "elements").getArray())
        for (const auto& e : *elems)
        {
            TopBarElement el;
            el.id = str (e, "id");
            el.label = juce::String::fromUTF8 (str (e, "label").toRawUTF8());
            el.rect = rectFrom (e);
            el.divider = (bool) child (e, "divider");
            topBarElements.push_back (el);
        }

    // Baked Roman numeral order: I..V -> exact plate angles.
    const float wanted[5] = { -1.82f, -61.02f, 61.61f, -120.29f, 123.87f };
    for (int i = 0; i < 5; ++i)
        orderAngleDeg[i] = wanted[i];

    if (auto* ctrls = child (root, "controls").getArray())
        for (const auto& c : *ctrls)
        {
            ControlSpec s;
            s.id = str (c, "id");
            s.label = str (c, "label");
            s.sprite = str (c, "sprite");
            s.type = str (c, "type");
            if (auto* ctr = child (c, "canvas").getArray())
                if (ctr->size() >= 2)
                    s.center = { (float) (double) (*ctr)[0], (float) (double) (*ctr)[1] };
            s.visualDiameter = num (c, "visual_diameter_canvas", 56.0f);
            s.spriteSize = num (c, "sprite_size_canvas", s.visualDiameter);
            s.spriteFraction = num (c, "sprite_fraction", 1.0f);
            s.hitRadius = num (c, "hit_radius_canvas", s.visualDiameter * 0.5f);
            s.recessRadius = num (c, "recess_radius_src", 0.0f);
            s.buttonToBaseRatio = num (c, "button_to_base_ratio", 0.6304f);
            s.buttonCover = num (c, "button_cover", 0.9f);
            if (auto* pos = child (c, "positions").getArray())
                for (const auto& p : *pos)
                    s.positions.push_back (p.toString());
            if (auto* led = child (c, "led").getDynamicObject())
            {
                s.hasLed = true;
                s.ledX = num (child (c, "led"), "x_src");
                s.ledY = num (child (c, "led"), "y_src");
            }
            controls.push_back (std::move (s));
        }

    const auto themeVar = child (root, "theme");
    juce::Colour engage = theme::colourFromString (str (themeVar, "led_engage"), theme::ledEngage());
    juce::Colour engageCore = theme::colourFromString (str (themeVar, "led_engage_core"), theme::ledEngageCore());
    juce::Colour siege = theme::colourFromString (str (themeVar, "led_siege"), theme::ledSiege());
    juce::Colour siegeCore = theme::colourFromString (str (themeVar, "led_siege_core"), theme::ledSiegeCore());

    if (auto* ls = child (root, "leds").getArray())
        for (const auto& l : *ls)
        {
            LedSpec s;
            s.id = str (l, "id");
            if (auto* ctr = child (l, "canvas").getArray())
                if (ctr->size() >= 2)
                    s.center = { (float) (double) (*ctr)[0], (float) (double) (*ctr)[1] };
            s.rLens = num (l, "r_lens_canvas", 13.45f);
            s.glowRadius = num (l, "glow_radius_canvas", s.rLens * 3.0f);
            s.onColour = (s.id == "CORE_SIEGE") ? siege : engage;
            s.coreColour = (s.id == "CORE_SIEGE") ? siegeCore : engageCore;
            leds.push_back (std::move (s));
        }

    loaded = ! controls.empty() && ! topBarElements.empty();
}

const LayoutData& LayoutData::instance()
{
    static LayoutData data;
    return data;
}

const ControlSpec* LayoutData::find (const juce::String& id) const
{
    for (const auto& c : controls)
        if (c.id == id)
            return &c;
    return nullptr;
}

const TopBarElement* LayoutData::findTopBar (const juce::String& id) const
{
    for (const auto& e : topBarElements)
        if (e.id == id)
            return &e;
    return nullptr;
}
} // namespace gk
