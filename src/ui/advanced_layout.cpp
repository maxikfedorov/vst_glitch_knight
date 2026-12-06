#include "advanced_layout.h"
#include "BinaryData.h"

namespace gk
{
namespace
{
juce::Rectangle<float> rectFrom (const juce::var& v)
{
    if (auto* o = v.getDynamicObject())
        return { (float) (double) o->getProperty ("x"),
                 (float) (double) o->getProperty ("y"),
                 (float) (double) o->getProperty ("w"),
                 (float) (double) o->getProperty ("h") };
    return {};
}

juce::String str (const juce::var& v)
{
    return v.toString();
}
} // namespace

AdvancedLayout::AdvancedLayout()
{
    const auto text = juce::String::fromUTF8 (BinaryData::advanced_layout_json,
                                              BinaryData::advanced_layout_jsonSize);
    parse (juce::JSON::parse (text));
}

void AdvancedLayout::parse (const juce::var& root)
{
    if (auto* o = root.getDynamicObject())
    {
        if (auto* d = o->getProperty ("drawer").getDynamicObject())
        {
            drawer = { (float) (double) d->getProperty ("x"),
                       (float) (double) d->getProperty ("y"),
                       (float) (double) d->getProperty ("w"),
                       (float) (double) d->getProperty ("h") };
            headerHeight = (float) (double) d->getProperty ("header_h");
            if (auto* r = d->getProperty ("right").getDynamicObject())
                scrollBounds = { (float) (double) r->getProperty ("x"),
                                 (float) (double) r->getProperty ("y"),
                                 (float) (double) r->getProperty ("w"),
                                 (float) (double) r->getProperty ("h") };
            if (auto* l = d->getProperty ("left").getDynamicObject())
                left = { (float) (double) l->getProperty ("x"),
                         (float) (double) l->getProperty ("y"),
                         (float) (double) l->getProperty ("w"),
                         (float) (double) l->getProperty ("tab_h") };
        }

        if (auto* s = o->getProperty ("spotlight").getDynamicObject())
        {
            holeRadius = (float) (double) s->getProperty ("hole_radius");
            spotlightTop = (float) (double) s->getProperty ("veil_top");
            spotlightAlpha = (float) (double) s->getProperty ("alpha");
        }

        headerReset = { 776.0f, 358.0f, 90.0f, 19.0f };
        headerClose = { 900.0f, 358.0f, 24.0f, 19.0f };

        if (auto* knobs = o->getProperty ("top_knobs").getDynamicObject())
            for (const auto& prop : knobs->getProperties())
            {
                auto* p = prop.value.getArray();
                if (p != nullptr && p->size() == 2)
                    topKnobs.set (prop.name.toString(),
                                  { (float) (double) (*p)[0], (float) (double) (*p)[1] });
            }

        if (auto* arr = o->getProperty ("tabs").getArray())
            for (const auto& tv : *arr)
            {
                auto* t = tv.getDynamicObject();
                if (t == nullptr)
                    continue;

                AdvTabSpec tab;
                tab.id = str (t->getProperty ("id"));
                tab.number = str (t->getProperty ("number"));
                tab.title = str (t->getProperty ("title"));
                tab.subtitle = str (t->getProperty ("subtitle"));
                tab.scrollTitle = str (t->getProperty ("scroll_title"));
                tab.scrollCaption = str (t->getProperty ("scroll_caption"));

                if (auto* groups = t->getProperty ("groups").getArray())
                    for (const auto& gv : *groups)
                    {
                        if (auto* g = gv.getDynamicObject())
                        {
                            AdvGroupSpec gs;
                            gs.id = str (g->getProperty ("id"));
                            gs.title = str (g->getProperty ("title"));
                            gs.bounds = rectFrom (gv);
                            tab.groups.add (gs);
                        }
                    }

                if (auto* ctrls = t->getProperty ("controls").getArray())
                    for (const auto& cv : *ctrls)
                    {
                        auto* c = cv.getDynamicObject();
                        if (c == nullptr)
                            continue;
                        AdvControlSpec cs;
                        cs.id = str (c->getProperty ("id"));
                        cs.type = str (c->getProperty ("type"));
                        cs.label = str (c->getProperty ("label"));
                        cs.group = str (c->getProperty ("group"));
                        cs.unit = str (c->getProperty ("unit"));
                        cs.title = str (c->getProperty ("title"));
                        cs.body = str (c->getProperty ("body"));
                        cs.onText = str (c->getProperty ("on_text"));
                        cs.offText = str (c->getProperty ("off_text"));
                        cs.bounds = rectFrom (cv);
                        cs.defaultValue = (float) (double) c->getProperty ("default");
                        cs.decimals = (int) c->getProperty ("decimals");

                        if (auto* choices = c->getProperty ("choices").getArray())
                            for (const auto& ch : *choices)
                                cs.choices.add (ch.toString());

                        if (auto* dim = c->getProperty ("dim_when").getDynamicObject())
                        {
                            cs.hasDim = true;
                            cs.dimParam = str (dim->getProperty ("param"));
                            cs.dimEquals = (bool) dim->getProperty ("equals");
                        }
                        cs.isLinked = ! c->getProperty ("linked").isVoid();
                        if (cs.isLinked)
                            if (auto* link = c->getProperty ("linked").getDynamicObject())
                                cs.linkedSource = str (link->getProperty ("source"));

                        tab.controls.add (cs);
                    }

                if (auto* sp = t->getProperty ("spotlight").getArray())
                    for (const auto& id : *sp)
                        tab.spotlight.add (id.toString());

                tabs.add (tab);
            }
    }
}

juce::Point<float> AdvancedLayout::getTopKnobCentre (const juce::String& id) const noexcept
{
    if (topKnobs.contains (id))
        return topKnobs[id];
    return {};
}

const AdvControlSpec* AdvancedLayout::findControl (const juce::String& id) const noexcept
{
    for (const auto& tab : tabs)
        for (const auto& c : tab.controls)
            if (c.id == id)
                return &c;
    return nullptr;
}
} // namespace gk
