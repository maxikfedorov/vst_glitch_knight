#include "sprite_mip_cache.h"
#include "BinaryData.h"

namespace gk
{
namespace
{
constexpr int kLevels[] = { 64, 96, 128, 160, 192, 256, 384, 512 };

struct AssetRef { const char* name; const char* data; int size; };

AssetRef assetTable[]
{
    { "pedal_body.png",  BinaryData::pedal_body_png,  BinaryData::pedal_body_pngSize  },
    { "knob_white.png",  BinaryData::knob_white_png,  BinaryData::knob_white_pngSize  },
    { "knob_black.png",  BinaryData::knob_black_png,  BinaryData::knob_black_pngSize  },
    { "sw_base.png",          BinaryData::sw_base_png,          BinaryData::sw_base_pngSize          },
    { "sw_lever_up.png",      BinaryData::sw_lever_up_png,     BinaryData::sw_lever_up_pngSize     },
    { "sw_lever_center.png",  BinaryData::sw_lever_center_png, BinaryData::sw_lever_center_pngSize },
    { "sw_lever_down.png",    BinaryData::sw_lever_down_png,   BinaryData::sw_lever_down_pngSize   },
    { "fs_base.png",     BinaryData::fs_base_png,     BinaryData::fs_base_pngSize     },
    { "fs_button.png",   BinaryData::fs_button_png,   BinaryData::fs_button_pngSize   },
    { "icon_undo.png",   BinaryData::icon_undo_png,   BinaryData::icon_undo_pngSize   },
    { "icon_redo.png",   BinaryData::icon_redo_png,   BinaryData::icon_redo_pngSize   },
    { "icon_lock_closed.png", BinaryData::icon_lock_closed_png, BinaryData::icon_lock_closed_pngSize },
    { "icon_lock_open.png",   BinaryData::icon_lock_open_png,   BinaryData::icon_lock_open_pngSize   },
};

juce::Image loadEmbedded (const char* data, int size)
{
    return juce::ImageFileFormat::loadFrom (data, (size_t) size);
}
} // namespace

SpriteMipCache::SpriteMipCache() = default;
SpriteMipCache::~SpriteMipCache() { cancelPendingUpdate(); }

void SpriteMipCache::loadAll()
{
    for (const auto& a : assetTable)
    {
        Entry e;
        e.source = loadEmbedded (a.data, a.size);
        if (e.source.isValid())
        {
            buildLevels (e);
            entries[a.name] = std::move (e);
        }
    }
}

void SpriteMipCache::buildLevels (Entry& e) const
{
    e.levels.clear();
    const int srcW = e.source.getWidth();
    for (const int target : kLevels)
    {
        if (target > srcW)
            continue;
        const float factor = (float) target / (float) srcW;
        const int h = juce::jmax (1, juce::roundToInt ((float) e.source.getHeight() * factor));
        juce::Image level (juce::Image::ARGB, target, h, true);
        {
            juce::Graphics g (level);
            g.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
            g.drawImage (e.source, juce::Rectangle<float> (0.0f, 0.0f, (float) target, (float) h));
        }
        e.levels.emplace_back (target, std::move (level));
    }
    if (e.levels.empty() && e.source.isValid())
        e.levels.emplace_back (srcW, e.source);
}

juce::Image SpriteMipCache::get (const juce::String& assetName, float targetPx,
                                 float pixelScale, float oversample) const
{
    const auto it = entries.find (assetName);
    if (it == entries.end())
        return {};

    const auto& levels = it->second.levels;
    if (levels.empty())
        return it->second.source;   // never return an empty image

    const float wanted = juce::jmax (1.0f, targetPx * juce::jmax (1.0f, pixelScale)
                                              * juce::jmax (1.0f, oversample));
    for (const auto& l : levels)
        if ((float) l.first >= wanted)
            return l.second;

    return levels.back().second;
}

juce::Image SpriteMipCache::getSource (const juce::String& assetName) const
{
    const auto it = entries.find (assetName);
    return it == entries.end() ? juce::Image{} : it->second.source;
}

bool SpriteMipCache::contains (const juce::String& assetName) const
{
    return entries.find (assetName) != entries.end();
}

float SpriteMipCache::sourceSize (const juce::String& assetName) const
{
    const auto it = entries.find (assetName);
    return it == entries.end() ? 0.0f : (float) it->second.source.getWidth();
}

void SpriteMipCache::refreshForScale (float pixelScale)
{
    if (std::abs (pixelScale - lastScale) < 0.01f)
        return;
    lastScale = pixelScale;
    triggerAsyncUpdate();
}

void SpriteMipCache::handleAsyncUpdate()
{
    // Levels are scale-independent in this design (a dense ladder covers all
    // physical scales); rebuilding is only needed if a level was missing.
    for (auto& [name, entry] : entries)
        if (entry.levels.empty())
            buildLevels (entry);
}
} // namespace gk
